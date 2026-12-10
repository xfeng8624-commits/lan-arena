# -*- coding: utf-8 -*-
"""启动入口：一台教师机运行服务，普通路由器提供局域网接入。

    python server.py
"""
import os
import random
import socket
import string
import sys
import threading
import time
import webbrowser

BASE = os.path.dirname(os.path.abspath(__file__))
FROZEN = bool(getattr(sys, "frozen", False))
if FROZEN:                                     # 打包成 EXE 后资源解压到 _MEIPASS
    BASE = getattr(sys, "_MEIPASS", BASE)
sys.path.insert(0, BASE)

from room import Room          # noqa: E402
import web                     # noqa: E402
from rules import config as C  # noqa: E402


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def lan_ips():
    """列出本机所有可能的局域网地址，按课堂最可能使用的顺序排。"""
    found = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in found and not ip.startswith("127."):
                found.append(ip)
    except Exception:
        pass
    primary = lan_ip()
    if primary not in found and not primary.startswith("127."):
        found.insert(0, primary)

    def score(ip):
        if ip.startswith("192.168."):
            return 0
        if ip.startswith("10."):
            return 1
        if ip.startswith("172."):
            return 3
        return 2

    rest = sorted([x for x in found if x != primary], key=score)
    return ([primary] + rest) if primary in found else rest


def simulate(room):
    while True:
        try:
            room.tick()
        except Exception as e:                     # 单帧异常不应该让整局停掉
            print("[tick error]", repr(e))
        time.sleep(C.TICK)


def main():
    room = Room()
    key = "".join(random.choice(string.ascii_uppercase + string.digits) for _ in range(6))
    root = os.path.join(BASE, "static")

    port, httpd = 8770, None
    ips = lan_ips() or ["127.0.0.1"]
    ip = ips[0]
    while port < 8799:
        try:
            httpd = web.make_server(room, key, root, port,
                                    "http://%s:%d" % (ip, port),
                                    ["http://%s:%d" % (x, port) for x in ips])
            break
        except OSError:
            port += 1
    if httpd is None:
        print("8770-8798 端口都被占用，请关闭占用程序后重试。")
        return

    print("")
    print("  ============================================")
    print("   局域网擂台  已开房")
    print("  ============================================")
    print("   学生入口   http://%s:%d/" % (ip, port))
    if len(ips) > 1:
        print("   其他网卡   %s" % "   ".join(ips[1:]))
    print("   观战页     http://%s:%d/screen" % (ip, port))
    print("   教师台     http://127.0.0.1:%d/teacher?key=%s" % (port, key))
    print("  --------------------------------------------")
    print("   本机调试   http://127.0.0.1:%d/" % port)
    print("   教师口令   %s" % key)
    print("   按 Ctrl+C 结束")
    print("")

    threading.Thread(target=simulate, args=(room,), daemon=True).start()

    try:
        if not os.environ.get("NO_BROWSER"):
            webbrowser.open("http://127.0.0.1:%d/teacher?key=%s" % (port, key))
    except Exception:
        pass

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n  房间已关闭。")
    finally:
        httpd.server_close()
        if FROZEN:
            try:
                input("  按回车退出…")
            except Exception:
                pass


if __name__ == "__main__":
    main()