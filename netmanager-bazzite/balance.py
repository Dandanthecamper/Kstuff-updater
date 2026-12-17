#!/usr/bin/python3
# Root helper for Network Manager. Runs only through sudo; validates everything.
import sys, re, ipaddress, subprocess

IF = re.compile(r"^[A-Za-z0-9_.:-]{1,15}$")


def ip(*a, check=True):
    return subprocess.run(["/usr/sbin/ip" if __import__("os").path.exists("/usr/sbin/ip") else "ip"] + list(a), check=check, capture_output=True, text=True)


def default_routes():
    return ip("route", "show", "default", check=False).stdout


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(2)
    if a[0] == "status":
        print("on" if "nexthop" in default_routes() else "off")
        return
    if a[0] == "off":
        ip("route", "del", "default", "metric", "0", check=False)
        for t in ("100", "101"):
            ip("rule", "del", "pref", t, check=False)
            ip("route", "flush", "table", t, check=False)
        return
    if a[0] == "on" and len(a) == 9:
        links = []
        for i in (1, 5):
            dev, gw, src, w = a[i], a[i + 1], a[i + 2], a[i + 3]
            if not IF.match(dev):
                sys.exit("bad device")
            gw, src = str(ipaddress.IPv4Address(gw)), str(ipaddress.IPv4Address(src))
            w = int(w)
            if not 1 <= w <= 255:
                sys.exit("bad weight")
            links.append((dev, gw, src, w))
        subprocess.run(["sysctl", "-w", "net.ipv4.fib_multipath_hash_policy=1"], check=False, capture_output=True)
        for n, (dev, gw, src, w) in enumerate(links):
            t = str(100 + n)
            ip("route", "replace", "default", "via", gw, "dev", dev, "table", t)
            ip("rule", "del", "pref", t, check=False)
            ip("rule", "add", "from", src, "table", t, "pref", t)
        cmd = ["route", "replace", "default", "scope", "global"]
        for dev, gw, src, w in links:
            cmd += ["nexthop", "via", gw, "dev", dev, "weight", str(w)]
        ip(*cmd)
        return
    sys.exit(2)


try:
    main()
except subprocess.CalledProcessError as e:
    sys.exit((e.stderr or str(e)).strip())
