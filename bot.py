# -*- coding: utf-8 -*-
"""练习机器人：一个人也能测规则。

    python bot.py                        # 默认加入第 2 组，名字叫 机器人2
    python bot.py 3 机器人3               # 指定组号与名字
"""
import json
import math
import random
import sys
import time
import urllib.error
import urllib.request

BASE = sys.argv[1] if sys.argv[1:] and sys.argv[1].startswith("http") else "http://127.0.0.1:8770"
ARGS = [a for a in sys.argv[1:] if not a.startswith("http")]
TEAM = ARGS[0] if len(ARGS) > 0 else "2"
NAME = ARGS[1] if len(ARGS) > 1 else ("机器人" + TEAM)
CHARS = ["liang", "adi", "jayden", "luna", "huomian", "nalin"]

seq = 0


def post(path, body):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    global seq
    r = post("/api/join", {"name": NAME, "team": TEAM, "char": random.choice(CHARS)})
    if not r.get("ok"):
        print("加入失败：", r.get("error"))
        return
    token, my_id = r["token"], r["id"]
    state = r["state"]
    print("%s 已加入第 %s 组" % (NAME, r["team"]))

    target = (800, 500)
    last_pick = 0.0

    try:
        while True:
            me = next((p for p in state["players"] if p["id"] == my_id), None)
            if me is None:
                break

            dx = dy = 0
            attack = dash = False
            if me["alive"]:
                enemies = [p for p in state["players"]
                           if p["team"] != me["team"] and p["alive"]]
                nearest, nd = None, 1e9
                for e in enemies:
                    d = math.hypot(e["x"] - me["x"], e["y"] - me["y"])
                    if d < nd:
                        nearest, nd = e, d

                if nearest and nd < 420:
                    ang = math.atan2(nearest["y"] - me["y"], nearest["x"] - me["x"])
                    dx, dy = math.cos(ang), math.sin(ang)
                    if nd <= 70:
                        attack = True
                    if nd < 140 and random.random() < 0.04:
                        dash = True
                    if nd > 200:
                        dx, dy = dx, dy
                else:
                    now = time.time()
                    if now - last_pick > 3 or math.hypot(target[0] - me["x"], target[1] - me["y"]) < 60:
                        target = (random.randint(200, 1400), random.randint(180, 820))
                        last_pick = now
                    ang = math.atan2(target[1] - me["y"], target[0] - me["x"])
                    dx, dy = math.cos(ang), math.sin(ang)

            seq += 1
            try:
                res = post("/api/input", {"token": token, "seq": seq,
                                          "dx": int(round(dx)), "dy": int(round(dy)),
                                          "attack": attack, "dash": dash})
            except urllib.error.HTTPError as e:
                if e.code == 401:
                    print("会话失效，退出")
                    return
                raise
            if not res.get("ok"):
                if res.get("error") == "session":
                    print("会话失效，退出")
                    return
            else:
                state = res["state"]
            time.sleep(0.13)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            post("/api/leave", {"token": token})
        except Exception:
            pass
        print("%s 已离开" % NAME)


if __name__ == "__main__":
    main()
