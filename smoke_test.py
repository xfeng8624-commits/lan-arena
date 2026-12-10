# -*- coding: utf-8 -*-
"""冒烟测试：把规则一条条跑一遍，全部通过再交给学生。

    python smoke_test.py
"""
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from room import Room                # noqa: E402
import web                           # noqa: E402
from rules import config as C        # noqa: E402

PORT = 8899
ok_all = True


def check(name, cond, extra=""):
    global ok_all
    ok_all = ok_all and bool(cond)
    print(("  [PASS] " if cond else "  [FAIL] ") + name + (("  " + str(extra)) if extra else ""))


def http(path, body=None, method=None):
    url = "http://127.0.0.1:%d%s" % (PORT, path)
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method or ("POST" if body is not None else "GET"))
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.read().decode("utf-8")


def main():
    room = Room()
    httpd = web.make_server(room, "TEST", os.path.join(BASE, "static"), PORT)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    threading.Thread(target=lambda: [room.tick() or time.sleep(C.TICK) for _ in iter(int, 1)],
                     daemon=True).start()
    time.sleep(0.3)

    print("\n一、页面与接口")
    page = http("/")
    check("学生页可访问", "局域网擂台" in page)
    check("观战页可访问", "观战" in http("/screen"))
    check("教师页可访问", "教师台" in http("/teacher"))
    info = json.loads(http("/api/info"))
    check("角色配置返回 6 个", len(info["chars"]) == 6, len(info["chars"]))

    print("\n二、加入与分组")
    toks = []
    for i in range(4):
        r = json.loads(http("/api/join", {"name": "P%d" % i, "team": str(i + 1), "char": "liang"}))
        check("第 %d 组加入" % (i + 1), r["ok"], r.get("error", ""))
        toks.append(r["token"])
    r = json.loads(http("/api/join", {"name": "P4", "team": "1", "char": "luna"}))
    check("各组人数差校验生效", (not r["ok"]), r.get("error", ""))

    with room.lock:
        room.set_mode("practice")
        ps = list(room.players.values())
        for p in ps:
            p.protected_until = 0
        ps[0].x, ps[0].y = 800, 500
        ps[0].face_x, ps[0].face_y = 1, 0
        ps[1].x, ps[1].y = 860, 500
        ps[0].next_attack_at = 0

    print("\n三、战斗判定")
    snap = json.loads(http("/api/input", {"token": toks[0], "seq": 1, "dx": 0, "dy": 0, "attack": True}))
    p1 = [p for p in snap["state"]["players"] if p["team"] == "2"][0]
    check("命中扣 34 点", abs(p1["hp"] - 66) < 0.6, p1["hp"])

    snap = json.loads(http("/api/input", {"token": toks[0], "seq": 2, "dx": 0, "dy": 0, "attack": True}))
    p1 = [p for p in snap["state"]["players"] if p["team"] == "2"][0]
    check("冷却内不重复结算", abs(p1["hp"] - 66) < 0.6, p1["hp"])

    with room.lock:
        p0 = room.players[toks[0]]
        p0.next_attack_at = 0
        p0.face_x, p0.face_y = -1, 0        # 转身，目标在背后
        p0.x, p0.y = 800, 500
        room.players[toks[1]].x = 860
        room.players[toks[1]].y = 500
    snap = json.loads(http("/api/input", {"token": toks[0], "seq": 3, "dx": 0, "dy": 0, "attack": True}))
    p1 = [p for p in snap["state"]["players"] if p["team"] == "2"][0]
    check("背后目标不命中（扇形生效）", abs(p1["hp"] - 66) < 0.6, p1["hp"])

    with room.lock:
        p0 = room.players[toks[0]]
        p0.face_x, p0.face_y = 1, 0
        p0.next_attack_at = 0
        mate = room.players[toks[1]]
        mate.team = p0.team
        mate.x, mate.y = 850, 500
        mate.hp = 100
    snap = json.loads(http("/api/input", {"token": toks[0], "seq": 4, "dx": 0, "dy": 0, "attack": True}))
    mate = [p for p in snap["state"]["players"] if p["id"] == room.players[toks[1]].id][0]
    check("同组免伤（同组不是合法目标）", abs(mate["hp"] - 100) < 0.6, mate["hp"])
    with room.lock:
        room.players[toks[1]].team = "2"

    print("\n四、击倒与保护")
    with room.lock:
        p0 = room.players[toks[0]]
        p1 = room.players[toks[1]]
        p1.hp = 10
        p0.next_attack_at = 0
        p0.x, p0.y = 800, 500
        p1.x, p1.y = 850, 500
        p1.protected_until = 0
    snap = json.loads(http("/api/input", {"token": toks[0], "seq": 5, "dx": 0, "dy": 0, "attack": True}))
    p1 = [p for p in snap["state"]["players"] if p["id"] == room.players[toks[1]].id][0]
    check("血量归零后倒地", p1["alive"] is False)
    check("击倒计入个人数据", p1["deaths"] >= 1 and [p for p in snap["state"]["players"] if p["id"] == room.players[toks[0]].id][0]["kills"] >= 1)
    check("练习模式不计分", snap["state"]["teams"][0]["score"] == 0)
    time.sleep(2.5)
    snap = json.loads(http("/api/input", {"token": toks[1], "seq": 6, "dx": 0, "dy": 0}))
    p1 = [p for p in snap["state"]["players"] if p["id"] == room.players[toks[1]].id][0]
    check("2.2 秒后重生满血", p1["alive"] is True and p1["hp"] == p1["max"], p1["hp"])
    check("重生带保护", p1["prot"] is True)

    print("\n五、箱子与掉落")
    with room.lock:
        room.loot.add_drop("weapon", 900, 500, 5.0, room.now)
        p0 = room.players[toks[0]]
        p0.x, p0.y = 880, 500
        p0.protected_until = 0
        p0.weapon = None
    time.sleep(0.2)
    room.tick()
    check("38 单位内自动拾取武器", room.players[toks[0]].weapon == "staff", room.players[toks[0]].weapon)
    with room.lock:
        p = room.players[toks[0]]
        p.weapon = None
        room.loot.add_drop("weapon", 100, 100, 0.05, room.now)
    time.sleep(0.4)
    room.tick()
    check("掉落到期后消失", len([d for d in room.loot.drops.values() if d["x"] == 100]) == 0)

    print("\n六、防刷分与得分加成")
    with room.lock:
        room.mode = "match"
        room.match_phase = "battle"
        room.now = time.monotonic()
        room.first_blood = True                  # 本局首杀奖励已经用掉
        team_before = room.teams["1"]["round"]
        victim = room.players[toks[1]]
        attacker = room.players[toks[0]]
        attacker.streak = 1                      # 不叠加连杀奖励
        victim.last_scored_team = None
        room.score.on_knockdown(room, victim, attacker, room.now)
        room.score.on_knockdown(room, victim, attacker, room.now + 1.0)
        gained = room.teams["1"]["round"] - team_before
    check("20 秒内重复击倒只计一次分", gained == 1, gained)

    with room.lock:
        room.first_blood = False
        room.now = time.monotonic()
        victim = room.players[toks[2]]
        attacker = room.players[toks[0]]
        attacker.streak = 1
        victim.last_scored_team = None
        before = room.teams[attacker.team]["round"]
        room.score.on_knockdown(room, victim, attacker, room.now)
        first_gain = room.teams[attacker.team]["round"] - before
        check("首杀额外加 1 分", first_gain == 2, first_gain)

    with room.lock:
        room.now = time.monotonic()
        victim = room.players[toks[3]]
        attacker = room.players[toks[0]]
        attacker.streak = 3                      # 连杀 3 人
        victim.last_scored_team = None
        before = room.teams[attacker.team]["round"]
        room.score.on_knockdown(room, victim, attacker, room.now)
        triple = room.teams[attacker.team]["round"] - before
        check("连杀 3 人得 3 分（1+2）", triple == 3, triple)
        attacker.streak = 1

    print("\n六·五、新机制（金箱 / 史诗武器 / 毒圈）")
    with room.lock:
        room.mode = "practice"
        room.match_phase = "battle"
        room.now = time.monotonic()
        room.loot.boxes.clear()
        room.loot.drops.clear()
        room.supply.next_gold = 0
        room.supply.tick(room, room.now)
        gold = [b for b in room.loot.boxes.values() if b.get("kind") == "gold"]
    check("中场刷出金箱", len([b for b in gold]) == 1, len(gold))
    with room.lock:
        box = gold[0]
        p = room.players[toks[0]]
        for _ in range(C.GOLD_HP):
            room.loot.hit_box(room, room.players[toks[0]], box, room.now)
        epic = [d for d in room.loot.drops.values() if d["kind"] == "epic"]
    check("金箱打碎掉史诗武器", len(epic) == 1, len(epic))
    with room.lock:
        p = room.players[toks[0]]
        p.weapon = "epic"
        sp = p.speed(room.now)
        p.weapon = None
        base = p.speed(room.now)
    check("重刃伤害高于长棍", C.WEAPONS["epic"]["dmg"] > C.WEAPONS["staff"]["dmg"],
          C.WEAPONS["epic"]["dmg"])
    check("重刃拖慢移速（有代价）", sp < base, (round(sp), round(base)))

    with room.lock:
        room.set_mode("match")
        room.match_phase = "battle"
        room.round_start = room.now
        inset0 = room.storm_inset()
        room.round_start = room.now - (C.STORM_START + C.STORM_TIME + 5)
        inset1 = room.storm_inset()
        fx, fy = room.push_to_field(0, 0, 18)
    check("开战初期不缩圈", inset0 == 0, inset0)
    check("时间到后缩到上限", abs(inset1 - C.STORM_INSET_MAX) < 1, inset1)
    check("缩圈把角色压在边界内", fx > 200 and fy > 200, (round(fx), round(fy)))
    check("快照带毒圈信息", "storm" in room.snapshot() and room.snapshot()["storm"]["inset"] > 0)

    print("\n七、排序")
    with room.lock:
        room.teams["1"]["round"] = 5
        room.teams["2"]["round"] = 5
        room.teams["1"]["kills"] = 5
        room.teams["2"]["kills"] = 5
        room.teams["1"]["first_at"] = 12.0
        room.teams["2"]["first_at"] = 8.0
        rows = room.score.snapshot(room)["teams"]
    check("同分同击倒时先得分者在前", rows[0]["team"] == "2", [r["team"] for r in rows[:3]])

    print("\n八、阶段推进")
    with room.lock:
        room.set_mode("match")
    check("进入准备阶段", room.match_phase == "ready" and room.round == 1)
    with room.lock:
        room.phase_end = time.monotonic() - 0.01
    room.tick()
    check("准备结束后开战", room.match_phase == "battle")
    check("快照带对战倒计时", room.snapshot()["ends_in"] > 0)

    print("\n九、输入校验")
    with room.lock:
        p = room.players[toks[0]]
        old = p.seq
    http("/api/input", {"token": toks[0], "seq": old, "dx": 1, "dy": 0})
    check("旧序号不推进状态", room.players[toks[0]].seq == old)
    r = json.loads(http("/api/leave", {"token": toks[2]}))
    check("离开房间成功", r["ok"])

    print("\n十、静态资源")
    for path in ("/static/css/style.css", "/static/js/render.js", "/static/js/game.js", "/static/js/net.js"):
        try:
            http(path)
            check(path + " 可访问", True)
        except Exception as e:
            check(path + " 可访问", False, e)

    httpd.shutdown()
    print("\n" + ("全部通过" if ok_all else "有失败项，请检查上面的 FAIL"))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())