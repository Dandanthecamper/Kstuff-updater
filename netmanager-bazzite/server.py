#!/usr/bin/env python3
"""Network Manager - web UI for NetworkManager (nmcli) on Bazzite. Stdlib only."""
import os, sys, json, re, time, hmac, hashlib, secrets, subprocess, ipaddress, getpass, threading
import socket, ssl, http.client, urllib.parse, queue, shutil
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

HERE = os.path.dirname(os.path.abspath(__file__))
try:
    VERSION = open(os.path.join(HERE, "VERSION")).read().strip() or "1.2"
except OSError:
    VERSION = "1.2"
CFG_DIR = os.path.expanduser("~/.config/netmanager")
CFG_FILE = os.path.join(CFG_DIR, "config.json")
LOG_FILE = os.path.join(CFG_DIR, "errors.log")
IFACE_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,15}$")
HOST_RE = re.compile(r"^[A-Za-z0-9.-]{1,253}$")
SESSIONS = {}
LOCK = threading.Lock()


def load_cfg():
    try:
        with open(CFG_FILE) as f:
            c = json.load(f)
    except Exception:
        c = {}
    c.setdefault("port", 8787)
    c.setdefault("lan", False)
    c.setdefault("profiles", [])
    return c


def save_cfg(c):
    os.makedirs(CFG_DIR, mode=0o700, exist_ok=True)
    tmp = CFG_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(c, f, indent=2)
    os.chmod(tmp, 0o600)
    os.replace(tmp, CFG_FILE)


def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200000).hex()
    return salt, h


def check_pw(pw):
    c = load_cfg()
    if "pw_hash" not in c:
        return False
    _, h = hash_pw(pw, c["pw_salt"])
    return hmac.compare_digest(h, c["pw_hash"])


def set_pw(pw):
    c = load_cfg()
    c["pw_salt"], c["pw_hash"] = hash_pw(pw)
    save_cfg(c)


def log_err(msg):
    try:
        os.makedirs(CFG_DIR, mode=0o700, exist_ok=True)
        with open(LOG_FILE, "a") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg.replace("\n", " | ") + "\n")
    except Exception:
        pass


def run(args, timeout=40, inp=None):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, input=inp)
        return p.returncode, p.stdout, p.stderr.strip()
    except FileNotFoundError:
        return 127, "", args[0] + " not found"
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


def nm(*args, timeout=40):
    rc, out, err = run(["nmcli"] + list(args), timeout)
    if rc != 0:
        log_err("nmcli %s -> %s" % (" ".join(args), err or out))
    return rc, out, err


def split_t(line):
    """Split nmcli terse line on unescaped colons."""
    parts, cur, i = [], "", 0
    while i < len(line):
        ch = line[i]
        if ch == "\\" and i + 1 < len(line):
            cur += line[i + 1]
            i += 2
            continue
        if ch == ":":
            parts.append(cur)
            cur = ""
        else:
            cur += ch
        i += 1
    parts.append(cur)
    return parts


def read_int(path):
    try:
        with open(path) as f:
            return int(f.read().strip())
    except Exception:
        return 0


def dev_show(dev):
    rc, out, _ = nm("-t", "-f", "GENERAL.HWADDR,GENERAL.MTU,GENERAL.CONNECTION,IP4.ADDRESS,IP4.GATEWAY,IP4.DNS", "device", "show", dev)
    d = {"ip": [], "dns": []}
    if rc != 0:
        return d
    for line in out.splitlines():
        k, _, v = line.partition(":")
        k = re.sub(r"\[\d+\]", "", k)
        v = v.replace("\\:", ":")
        if k == "GENERAL.HWADDR":
            d["mac"] = v
        elif k == "GENERAL.MTU":
            d["mtu"] = int(v) if v.isdigit() else 0
        elif k == "GENERAL.CONNECTION":
            d["conn"] = v if v != "--" else ""
        elif k == "IP4.ADDRESS" and v:
            d["ip"].append(v)
        elif k == "IP4.GATEWAY":
            d["gw"] = v if v != "--" else ""
        elif k == "IP4.DNS" and v:
            d["dns"].append(v)
    return d


def conn_props(name):
    rc, out, _ = nm("-t", "-g", "ipv4.method,ipv4.route-metric", "connection", "show", name)
    lines = out.split("\n") if rc == 0 else []
    method = lines[0] if lines else ""
    metric = lines[1] if len(lines) > 1 else ""
    return method, int(metric) if metric.lstrip("-").isdigit() else -1


def wifi_active(dev):
    rc, out, _ = nm("-t", "-f", "IN-USE,SSID,SIGNAL,RATE,CHAN,FREQ", "device", "wifi", "list", "ifname", dev, "--rescan", "no")
    if rc != 0:
        return {}
    for line in out.splitlines():
        p = split_t(line)
        if len(p) >= 6 and p[0] == "*":
            return {"ssid": p[1], "signal": p[2], "rate": p[3], "chan": p[4], "freq": p[5]}
    return {}


def list_devices():
    rc, out, err = nm("-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device")
    if rc != 0:
        raise RuntimeError(err or "nmcli failed")
    res = []
    for line in out.splitlines():
        p = split_t(line)
        if len(p) < 3 or p[1] in ("loopback", "wifi-p2p"):
            continue
        dev, typ, state = p[0], p[1], p[2]
        if not IFACE_RE.match(dev) or dev.startswith(("veth", "docker", "podman", "virbr", "cni", "flannel")):
            continue
        d = dev_show(dev)
        base = "/sys/class/net/" + dev
        item = {"dev": dev, "type": typ, "state": state, "on": state.startswith("connected"),
                "conn": d.get("conn", ""), "mac": d.get("mac", ""), "mtu": d.get("mtu", 0),
                "ip": d.get("ip", []), "gw": d.get("gw", ""), "dns": d.get("dns", []),
                "rx": read_int(base + "/statistics/rx_bytes"), "tx": read_int(base + "/statistics/tx_bytes"),
                "speed": "", "method": "", "metric": -1, "wifi": {}}
        if item["conn"]:
            item["method"], item["metric"] = conn_props(item["conn"])
        if typ == "ethernet":
            sp = read_int(base + "/speed")
            item["speed"] = "%d Mb/s" % sp if sp > 0 else ""
        if typ == "wifi" and item["on"]:
            item["wifi"] = wifi_active(dev)
            if item["wifi"].get("rate"):
                item["speed"] = item["wifi"]["rate"]
        res.append(item)
    return res


def find_dev(dev):
    if not IFACE_RE.match(dev or ""):
        raise ValueError("Invalid adapter name")
    for d in list_devices():
        if d["dev"] == dev:
            return d
    raise ValueError("Adapter not found")


def need_conn(d):
    if not d["conn"]:
        raise ValueError("This adapter has no active profile. Enable it first, then retry.")
    return d["conn"]


def act_power(body):
    dev = body.get("dev", "")
    if not IFACE_RE.match(dev):
        raise ValueError("Invalid adapter name")
    if body.get("on"):
        rc, out, err = nm("device", "connect", dev)
    else:
        rc, out, err = nm("device", "disconnect", dev)
    if rc != 0:
        raise RuntimeError(err or out)
    return {"msg": ("Enabled " if body.get("on") else "Disabled ") + dev}


def apply_ip(dev, mode, ip, gw, dns, mtu):
    d = find_dev(dev)
    name = need_conn(d)
    args = ["connection", "modify", name]
    if mode == "static":
        iface = ipaddress.IPv4Interface(ip if "/" in ip else ip + "/24")
        g = str(ipaddress.IPv4Address(gw)) if gw else ""
        args += ["ipv4.method", "manual", "ipv4.addresses", str(iface), "ipv4.gateway", g]
    else:
        args += ["ipv4.method", "auto", "ipv4.addresses", "", "ipv4.gateway", ""]
    dl = [str(ipaddress.IPv4Address(x)) for x in re.split(r"[,\s]+", dns.strip()) if x] if dns else []
    args += ["ipv4.dns", " ".join(dl), "ipv4.ignore-auto-dns", "yes" if dl else "no"]
    mtu = int(mtu or 0)
    if mtu and not 576 <= mtu <= 9000:
        raise ValueError("MTU must be between 576 and 9000 (0 = automatic)")
    prop = {"ethernet": "802-3-ethernet.mtu", "wifi": "802-11-wireless.mtu"}.get(d["type"])
    if prop:
        args += [prop, str(mtu)]
    rc, out, err = nm(*args)
    if rc != 0:
        raise RuntimeError(err or out)
    rc, out, err = nm("connection", "up", name, "ifname", dev, timeout=60)
    if rc != 0:
        raise RuntimeError("Saved, but could not reactivate: " + (err or out))
    return {"msg": "Applied to %s (%s)" % (dev, "static" if mode == "static" else "DHCP")}


def act_ip(body):
    return apply_ip(body.get("dev", ""), body.get("mode", "dhcp"), body.get("ip", ""), body.get("gw", ""), body.get("dns", ""), body.get("mtu", 0))


def act_priority(body):
    order = body.get("order", [])
    if not isinstance(order, list) or not order:
        raise ValueError("Empty order")
    devs = {d["dev"]: d for d in list_devices()}
    done = 0
    for i, dev in enumerate(order):
        d = devs.get(dev)
        if not d or not d["conn"]:
            continue
        m = str((i + 1) * 100)
        rc, _, err = nm("connection", "modify", d["conn"], "ipv4.route-metric", m, "ipv6.route-metric", m)
        if rc == 0:
            nm("device", "reapply", dev)
            done += 1
    return {"msg": "Priority updated on %d adapter(s)" % done}


def act_scan(body):
    dev = body.get("dev", "")
    if not IFACE_RE.match(dev):
        raise ValueError("Invalid adapter name")
    nm("device", "wifi", "rescan", "ifname", dev, timeout=15)
    time.sleep(2)
    rc, out, err = nm("-t", "-f", "IN-USE,SSID,SIGNAL,CHAN,FREQ,SECURITY", "device", "wifi", "list", "ifname", dev, "--rescan", "no")
    if rc != 0:
        raise RuntimeError(err or out)
    seen, nets = {}, []
    for line in out.splitlines():
        p = split_t(line)
        if len(p) < 6 or not p[1]:
            continue
        n = {"inuse": p[0] == "*", "ssid": p[1], "signal": int(p[2] or 0), "chan": p[3], "freq": p[4], "sec": p[5] or "Open"}
        key = (n["ssid"], n["freq"][:1])
        if key not in seen:
            seen[key] = n
            nets.append(n)
    nets.sort(key=lambda n: -n["signal"])
    return {"nets": nets}


def act_wifi_connect(body):
    dev, ssid, pw = body.get("dev", ""), body.get("ssid", ""), body.get("password", "")
    if not IFACE_RE.match(dev) or not ssid or ssid.startswith("-") or len(ssid) > 32:
        raise ValueError("Invalid adapter or network name")
    args = ["device", "wifi", "connect", ssid, "ifname", dev]
    if pw:
        args += ["password", pw]
    rc, out, err = nm(*args, timeout=60)
    if rc != 0:
        raise RuntimeError(err or out)
    return {"msg": "Connected to " + ssid}


def act_hotspot(body):
    dev = body.get("dev", "")
    if not IFACE_RE.match(dev):
        raise ValueError("Invalid adapter name")
    if body.get("on"):
        ssid, pw = body.get("ssid", ""), body.get("password", "")
        if not ssid or ssid.startswith("-") or len(ssid) > 32:
            raise ValueError("Enter a hotspot name (up to 32 characters)")
        if len(pw) < 8:
            raise ValueError("Hotspot password needs at least 8 characters")
        rc, out, err = nm("device", "wifi", "hotspot", "ifname", dev, "ssid", ssid, "password", pw, timeout=60)
        msg = "Hotspot started: " + ssid
    else:
        rc, out, err = nm("connection", "down", "Hotspot")
        msg = "Hotspot stopped"
    if rc != 0:
        raise RuntimeError(err or out)
    return {"msg": msg}


def act_share(body):
    d = find_dev(body.get("dev", ""))
    name = need_conn(d)
    method = "shared" if body.get("on") else "auto"
    args = ["connection", "modify", name, "ipv4.method", method]
    if method == "shared":
        args += ["ipv4.addresses", "", "ipv4.gateway", ""]
    rc, out, err = nm(*args)
    if rc == 0:
        rc, out, err = nm("connection", "up", name, "ifname", d["dev"], timeout=60)
    if rc != 0:
        raise RuntimeError(err or out)
    return {"msg": ("Sharing internet through " if method == "shared" else "Sharing stopped on ") + d["dev"]}


def act_bridge(body):
    if body.get("on"):
        slaves = body.get("slaves", [])
        devs = {d["dev"]: d for d in list_devices()}
        slaves = [s for s in slaves if s in devs and devs[s]["type"] == "ethernet"]
        if len(slaves) < 1:
            raise ValueError("Pick at least one Ethernet adapter (Wi-Fi cannot be bridged)")
        rc, out, err = nm("connection", "add", "type", "bridge", "ifname", "br0", "con-name", "br0", "stp", "no")
        if rc != 0:
            raise RuntimeError(err or out)
        for s in slaves:
            nm("connection", "add", "type", "bridge-slave", "ifname", s, "master", "br0", "con-name", "br0-" + s)
        rc, out, err = nm("connection", "up", "br0", timeout=60)
        if rc != 0:
            raise RuntimeError(err or out)
        return {"msg": "Bridge br0 created with " + ", ".join(slaves)}
    rc, out, _ = nm("-t", "-f", "NAME", "connection", "show")
    for n in out.splitlines():
        if n == "br0" or n.startswith("br0-"):
            nm("connection", "delete", n)
    return {"msg": "Bridge br0 removed"}


def act_ping(body):
    h = body.get("host", "")
    if not HOST_RE.match(h) or h.startswith("-"):
        raise ValueError("Invalid host")
    rc, out, err = run(["ping", "-c", "3", "-W", "2", h], timeout=15)
    return {"out": (out or err).strip()[-600:], "ok": rc == 0}


def act_profile_save(body):
    name = (body.get("name") or "").strip()[:40]
    if not name:
        raise ValueError("Enter a profile name")
    p = {"name": name, "mode": body.get("mode", "dhcp"), "ip": body.get("ip", ""), "gw": body.get("gw", ""), "dns": body.get("dns", ""), "mtu": int(body.get("mtu") or 0)}
    with LOCK:
        c = load_cfg()
        c["profiles"] = [x for x in c["profiles"] if x["name"] != name] + [p]
        save_cfg(c)
    return {"msg": "Profile saved: " + name}


def act_profile_delete(body):
    with LOCK:
        c = load_cfg()
        c["profiles"] = [x for x in c["profiles"] if x["name"] != body.get("name")]
        save_cfg(c)
    return {"msg": "Profile deleted"}


def act_profile_apply(body):
    c = load_cfg()
    for p in c["profiles"]:
        if p["name"] == body.get("name"):
            return apply_ip(body.get("dev", ""), p["mode"], p["ip"], p["gw"], p["dns"], p["mtu"])
    raise ValueError("Profile not found")


def act_admin_pw(body):
    if not check_pw(body.get("old", "")):
        raise ValueError("Current password is wrong")
    new = body.get("new", "")
    if len(new) < 6:
        raise ValueError("New password needs at least 6 characters")
    set_pw(new)
    return {"msg": "Password changed"}


def act_admin_lan(body):
    with LOCK:
        c = load_cfg()
        c["lan"] = bool(body.get("lan"))
        save_cfg(c)
    threading.Timer(1.0, lambda: os._exit(0)).start()
    return {"msg": "Saved. The service restarts in 1 second; reload the page (LAN access: " + ("on" if body.get("lan") else "off") + ")"}


def act_admin_clear(body):
    try:
        os.remove(LOG_FILE)
    except OSError:
        pass
    return {"msg": "Error log cleared"}


# ---------------- Combine: balance + fast download ----------------
HELPER = "/etc/netmanager/balance.py"
SO_BINDTODEVICE = 25
UA = "Mozilla/5.0 NetManager"
JOB = {"state": "idle"}
JOB_LOCK = threading.Lock()


def sudo_helper(*args):
    return run(["sudo", "-n", HELPER] + [str(a) for a in args], timeout=25)


def balance_status():
    if not os.path.exists(HELPER):
        return {"helper": False, "on": False}
    rc, out, _ = sudo_helper("status")
    return {"helper": rc == 0, "on": out.strip() == "on"}


def act_balance(body):
    st = balance_status()
    if not st["helper"]:
        raise ValueError("Balance helper not installed. Run install.sh again and type your sudo password when asked.")
    if not body.get("on"):
        rc, out, err = sudo_helper("off")
        if rc != 0:
            raise RuntimeError(err or out)
        for d in list_devices():
            if d["conn"] and d["type"] in ("wifi", "ethernet"):
                nm("device", "reapply", d["dev"])
        return {"msg": "Normal routing restored"}
    devs = body.get("devs", [])
    if not isinstance(devs, list) or len(devs) != 2 or devs[0] == devs[1]:
        raise ValueError("Pick exactly two adapters")
    share = int(body.get("share", 50))
    if not 10 <= share <= 90:
        raise ValueError("Share must be between 10 and 90")
    allp = {d["dev"]: d for d in list_devices()}
    args = []
    for dev, w in ((devs[0], max(1, round(share / 5))), (devs[1], max(1, round((100 - share) / 5)))):
        d = allp.get(dev)
        if not d or not d["on"] or not d["ip"] or not d["gw"]:
            raise ValueError("%s must be connected and have an IP address and gateway" % dev)
        args += [dev, d["gw"], d["ip"][0].split("/")[0], w]
    rc, out, err = sudo_helper("on", *args)
    if rc != 0:
        raise RuntimeError(err or out or "helper failed")
    return {"msg": "Balancing %s / %s at %d / %d" % (devs[0], devs[1], share, 100 - share)}


class BoundConn(http.client.HTTPConnection):
    def __init__(self, host, port, dev, https, timeout=25):
        super().__init__(host, port, timeout=timeout)
        self.dev, self.https = dev, https

    def connect(self):
        last = None
        for af, st, pr, _, sa in socket.getaddrinfo(self.host, self.port, 0, socket.SOCK_STREAM):
            s = None
            try:
                s = socket.socket(af, st, pr)
                s.setsockopt(socket.SOL_SOCKET, SO_BINDTODEVICE, self.dev.encode())
                s.settimeout(self.timeout)
                s.connect(sa)
                if self.https:
                    s = ssl.create_default_context().wrap_socket(s, server_hostname=self.host)
                self.sock = s
                return
            except OSError as e:
                last = e
                if s:
                    s.close()
        raise last or OSError("connect failed")


def open_range(url, dev, start=None, end=None):
    u = urllib.parse.urlsplit(url)
    https = u.scheme == "https"
    c = BoundConn(u.hostname, u.port or (443 if https else 80), dev, https)
    path = (u.path or "/") + ("?" + u.query if u.query else "")
    h = {"User-Agent": UA, "Accept-Encoding": "identity", "Connection": "close"}
    if start is not None:
        h["Range"] = "bytes=%d-%d" % (start, end)
    c.request("GET", path, headers=h)
    return c, c.getresponse()


def probe(url, dev):
    for _ in range(6):
        c, r = open_range(url, dev, 0, 0)
        try:
            if r.status in (301, 302, 303, 307, 308) and r.getheader("Location"):
                url = urllib.parse.urljoin(url, r.getheader("Location"))
                continue
            if r.status == 206:
                m = re.search(r"/(\d+)$", r.getheader("Content-Range") or "")
                if m:
                    return url, int(m.group(1)), True
            if r.status == 200:
                return url, int(r.getheader("Content-Length") or 0), False
            raise RuntimeError("Server answered %d" % r.status)
        finally:
            c.close()
    raise RuntimeError("Too many redirects")


def safe_name(url):
    n = urllib.parse.unquote(os.path.basename(urllib.parse.urlsplit(url).path)) or "download.bin"
    n = re.sub(r"[^\w.\- ]", "_", n)[:120].lstrip(".") or "download.bin"
    return n


def run_job(j):
    try:
        url, total, ranged = probe(j["url"], j["devs"][0])
        j["final"] = url
        d = os.path.expanduser("~/Downloads/NetManager")
        os.makedirs(d, exist_ok=True)
        name = safe_name(url)
        path = os.path.join(d, name)
        if os.path.exists(path):
            b, e = os.path.splitext(name)
            path = os.path.join(d, "%s-%d%s" % (b, int(time.time()), e))
        if total and shutil.disk_usage(d).free < total * 1.05:
            raise RuntimeError("Not enough free disk space")
        j["name"], j["path"], j["total"], j["ranged"] = os.path.basename(path), path, total, ranged
        part = path + ".part"
        fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
        if total:
            os.ftruncate(fd, total)
        j["state"] = "running"
        lk = threading.Lock()
        def add(dev, n):
            with lk:
                j["done"] += n
                j["per"][dev] += n
        if ranged and total:
            cs = max(512 * 1024, min(8 * 1024 * 1024, total // (j["conns"] * 3) or 1))
            q = queue.Queue()
            for i in range(0, total, cs):
                q.put((i, min(i + cs, total) - 1, 0))
            def worker(dev):
                while not j["cancel"] and j["state"] == "running":
                    try:
                        a, b, tries = q.get_nowait()
                    except queue.Empty:
                        return
                    got = 0
                    try:
                        c, r = open_range(url, dev, a, b)
                        try:
                            if r.status != 206:
                                raise RuntimeError("status %d" % r.status)
                            pos = a
                            while pos <= b:
                                buf = r.read(min(65536, b - pos + 1))
                                if not buf:
                                    raise RuntimeError("short read")
                                os.pwrite(fd, buf, pos)
                                pos += len(buf)
                                got += len(buf)
                                add(dev, len(buf))
                        finally:
                            c.close()
                    except Exception as e:
                        with lk:
                            j["done"] -= got
                            j["per"][dev] -= got
                        if tries >= 5:
                            j["error"] = "Chunk failed on %s: %s" % (dev, e)
                            j["state"] = "error"
                            return
                        q.put((a, b, tries + 1))
                        time.sleep(1.0)
            ts = [threading.Thread(target=worker, args=(dv,), daemon=True) for dv in j["assign"]]
        else:
            def single():
                dev = j["devs"][0]
                c, r = open_range(url, dev)
                try:
                    while not j["cancel"]:
                        buf = r.read(65536)
                        if not buf:
                            break
                        os.write(fd, buf)
                        add(dev, len(buf))
                finally:
                    c.close()
            ts = [threading.Thread(target=single, daemon=True)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        os.close(fd)
        if j["cancel"]:
            j["state"] = "cancelled"
            os.remove(part)
        elif j["state"] == "error":
            os.remove(part)
        elif total and j["done"] != total:
            j["state"], j["error"] = "error", "Size mismatch (%d of %d bytes)" % (j["done"], total)
            os.remove(part)
        else:
            os.replace(part, path)
            j["state"] = "done"
    except Exception as e:
        log_err("fast download: %s" % e)
        j["state"], j["error"] = "error", str(e)


def act_fd_start(body):
    global JOB
    url = (body.get("url") or "").strip()
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("Enter a link starting with http:// or https://")
    devs = body.get("devs", [])
    allp = {d["dev"]: d for d in list_devices()}
    devs = [d for d in devs if d in allp and allp[d]["on"]]
    if not devs:
        raise ValueError("Select at least one connected adapter")
    conns = max(2, min(16, int(body.get("conns", 8))))
    share = max(10, min(90, int(body.get("share", 50))))
    if len(devs) == 2:
        na = min(conns - 1, max(1, round(conns * share / 100)))
        assign = [devs[0]] * na + [devs[1]] * (conns - na)
    else:
        assign = [devs[i % len(devs)] for i in range(conns)]
    with JOB_LOCK:
        if JOB.get("state") in ("starting", "running"):
            raise ValueError("A download is already running")
        JOB = {"state": "starting", "url": url, "devs": devs, "assign": assign, "conns": conns, "done": 0,
               "per": {d: 0 for d in devs}, "total": 0, "name": safe_name(url), "path": "", "error": "",
               "cancel": False, "started": time.time(), "ranged": True}
        threading.Thread(target=run_job, args=(JOB,), daemon=True).start()
    return {"msg": "Download started"}


def act_fd_cancel(body):
    JOB["cancel"] = True
    return {"msg": "Cancelling..."}


def fd_status():
    j = JOB
    if j.get("state") == "idle":
        return {"state": "idle"}
    return {k: j[k] for k in ("state", "name", "path", "total", "done", "per", "error", "started", "ranged", "conns")}


# ---------------- Speed test (Cloudflare endpoints, forced through chosen adapters) ----------------
SPEED_HOST = os.environ.get("NM_SPEED_HOST", "speed.cloudflare.com")
SPEED_PORT = int(os.environ.get("NM_SPEED_PORT", "443"))
SPEED_FILE = os.path.join(CFG_DIR, "speed_history.json")
SPEED = {"state": "idle"}
SPEED_LOCK = threading.Lock()
DL_SECS, UL_SECS, RAMP = 8.0, 6.0, 1.5


def sp_conn(dev):
    return BoundConn(SPEED_HOST, SPEED_PORT, dev, SPEED_PORT == 443, timeout=15)


def sp_ping(dev, n=10):
    c = sp_conn(dev)
    ts = []
    try:
        for _ in range(n + 1):
            t = time.perf_counter()
            c.request("GET", "/__down?bytes=0", headers={"User-Agent": UA})
            r = c.getresponse()
            r.read()
            ts.append((time.perf_counter() - t) * 1000)
    finally:
        c.close()
    ts = ts[1:]
    srt = sorted(ts)
    jit = sum(abs(ts[i] - ts[i - 1]) for i in range(1, len(ts))) / max(1, len(ts) - 1)
    return srt[len(srt) // 2], jit


def sp_phase(j, devs, secs, kind):
    conns = 4 * len(devs)
    total = [0]
    lk = threading.Lock()
    t0 = time.perf_counter()
    end = t0 + secs
    chunk = os.urandom(512 * 1024)
    errs = []

    def worker(dev):
        try:
            c = sp_conn(dev)
            try:
                while time.perf_counter() < end and not j["cancel"]:
                    if kind == "down":
                        c.request("GET", "/__down?bytes=25000000", headers={"User-Agent": UA})
                        r = c.getresponse()
                        while time.perf_counter() < end and not j["cancel"]:
                            b = r.read(65536)
                            if not b:
                                break
                            with lk:
                                total[0] += len(b)
                        if time.perf_counter() >= end:
                            break
                        r.read()
                    else:
                        c.request("POST", "/__up", body=chunk, headers={"User-Agent": UA, "Content-Length": str(len(chunk))})
                        r = c.getresponse()
                        r.read()
                        with lk:
                            total[0] += len(chunk)
            finally:
                c.close()
        except Exception as e:
            errs.append(str(e))

    ts = [threading.Thread(target=worker, args=(devs[i % len(devs)],), daemon=True) for i in range(conns)]
    for t in ts:
        t.start()
    samples = [(0.0, 0)]
    while time.perf_counter() < end + 0.3 and any(t.is_alive() for t in ts):
        time.sleep(0.2)
        el = time.perf_counter() - t0
        with lk:
            samples.append((el, total[0]))
        back = [x for x in samples if x[0] >= el - 1.0]
        a, b = back[0], samples[-1]
        if b[0] > a[0]:
            j["cur"] = (b[1] - a[1]) * 8 / 1e6 / (b[0] - a[0])
    for t in ts:
        t.join(timeout=3)
    if total[0] == 0:
        raise RuntimeError(errs[0] if errs else "No data received. Does this adapter have internet?")
    el = min(samples[-1][0], secs)
    ramp = [x for x in samples if x[0] >= RAMP]
    if len(ramp) >= 2 and ramp[-1][0] > ramp[0][0]:
        return (ramp[-1][1] - ramp[0][1]) * 8 / 1e6 / (ramp[-1][0] - ramp[0][0])
    return total[0] * 8 / 1e6 / max(el, 0.1)


def save_hist(rec):
    with LOCK:
        try:
            with open(SPEED_FILE) as f:
                h = json.load(f)
        except Exception:
            h = []
        h.insert(0, rec)
        os.makedirs(CFG_DIR, mode=0o700, exist_ok=True)
        with open(SPEED_FILE, "w") as f:
            json.dump(h[:50], f)


def run_speed(j):
    try:
        for i, devs in enumerate(j["plan"]):
            if j["cancel"]:
                break
            j["idx"], j["label"], j["cur"] = i, " + ".join(devs), 0
            j["phase"] = "ping"
            pings = []
            ths = []
            def pp(d):
                pings.append(sp_ping(d))
            for d in devs:
                t = threading.Thread(target=pp, args=(d,))
                t.start()
                ths.append(t)
            for t in ths:
                t.join()
            if len(pings) != len(devs):
                raise RuntimeError("Ping failed. Does the adapter have internet?")
            ping = sum(x[0] for x in pings) / len(pings)
            jit = sum(x[1] for x in pings) / len(pings)
            j["phase"] = "download"
            dl = sp_phase(j, devs, DL_SECS, "down")
            j["phase"], j["cur"] = "upload", 0
            ul = sp_phase(j, devs, UL_SECS, "up")
            rec = {"t": int(time.time()), "label": " + ".join(devs), "devs": devs, "dl": round(dl, 1), "ul": round(ul, 1), "ping": round(ping, 1), "jitter": round(jit, 1)}
            j["res"].append(rec)
            save_hist(rec)
        j["state"] = "cancelled" if j["cancel"] else "done"
        j["phase"] = "done"
    except Exception as e:
        log_err("speed test: %s" % e)
        j["state"], j["error"] = "error", str(e)


def act_speed_start(body):
    global SPEED
    allp = {d["dev"]: d for d in list_devices()}
    devs = [d for d in body.get("devs", []) if d in allp and allp[d]["on"]]
    if not devs:
        raise ValueError("Select a connected adapter")
    if body.get("compare"):
        if len(devs) != 2:
            raise ValueError("Comparison needs exactly two adapters")
        plan = [[devs[0]], [devs[1]], devs]
    else:
        plan = [devs[:2]]
    with SPEED_LOCK:
        if SPEED.get("state") == "running":
            raise ValueError("A test is already running")
        SPEED = {"state": "running", "plan": plan, "idx": 0, "label": "", "phase": "ping", "cur": 0.0, "res": [], "error": "", "cancel": False}
        threading.Thread(target=run_speed, args=(SPEED,), daemon=True).start()
    return {"msg": "Speed test started"}


def act_speed_cancel(body):
    SPEED["cancel"] = True
    return {"msg": "Stopping..."}


def speed_status():
    j = SPEED
    if j.get("state") == "idle":
        return {"state": "idle"}
    return {k: j[k] for k in ("state", "plan", "idx", "label", "phase", "cur", "res", "error")}


def act_speed_clear(body):
    with LOCK:
        try:
            os.remove(SPEED_FILE)
        except OSError:
            pass
    return {"msg": "History cleared"}


POST_ROUTES = {
    "/api/power": act_power, "/api/ip": act_ip, "/api/priority": act_priority, "/api/scan": act_scan,
    "/api/wifi/connect": act_wifi_connect, "/api/hotspot": act_hotspot, "/api/share": act_share,
    "/api/bridge": act_bridge, "/api/ping": act_ping, "/api/profile/save": act_profile_save,
    "/api/profile/delete": act_profile_delete, "/api/profile/apply": act_profile_apply,
    "/api/admin/password": act_admin_pw, "/api/admin/lan": act_admin_lan, "/api/admin/clear": act_admin_clear,
    "/api/speed/start": act_speed_start, "/api/speed/cancel": act_speed_cancel, "/api/speed/clear": act_speed_clear,
    "/api/balance": act_balance, "/api/fd/start": act_fd_start, "/api/fd/cancel": act_fd_cancel,
}


class H(BaseHTTPRequestHandler):
    server_version = "NetManager/" + VERSION

    def log_message(self, *a):
        pass

    def send_json(self, obj, code=200, cookie=None):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(data)

    def host_ok(self):
        c = load_cfg()
        if c.get("lan"):
            return True
        h = (self.headers.get("Host") or "").split(":")[0]
        return h in ("localhost", "127.0.0.1", "[::1]")

    def authed(self):
        ck = self.headers.get("Cookie") or ""
        m = re.search(r"nmsid=([a-f0-9]+)", ck)
        return bool(m and SESSIONS.get(m.group(1), 0) > time.time())

    def do_GET(self):
        if not self.host_ok():
            return self.send_json({"error": "bad host"}, 403)
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            with open(os.path.join(HERE, "index.html"), "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if path == "/scene3d.js":
            with open(os.path.join(HERE, "scene3d.js"), "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "max-age=3600")
            self.end_headers()
            self.wfile.write(data)
            return
        if path == "/api/state":
            return self.send_json({"auth": self.authed(), "setup": "pw_hash" in load_cfg()})
        if not self.authed():
            return self.send_json({"error": "login required"}, 401)
        try:
            if path == "/api/devices":
                return self.send_json({"devs": list_devices(), "t": time.time()})
            if path == "/api/speed/status":
                return self.send_json(speed_status())
            if path == "/api/speed/history":
                try:
                    with open(SPEED_FILE) as f:
                        return self.send_json({"h": json.load(f)})
                except Exception:
                    return self.send_json({"h": []})
            if path == "/api/balance":
                return self.send_json(balance_status())
            if path == "/api/fd/status":
                return self.send_json(fd_status())
            if path == "/api/profiles":
                return self.send_json({"profiles": load_cfg()["profiles"]})
            if path == "/api/admin":
                rc, v, _ = run(["nmcli", "-v"])
                errs = []
                try:
                    with open(LOG_FILE) as f:
                        errs = f.read().splitlines()[-60:]
                except OSError:
                    pass
                c = load_cfg()
                return self.send_json({"lan": c["lan"], "port": c["port"], "nm": v.strip(), "errors": errs, "version": VERSION})
        except Exception as e:
            log_err("GET %s: %s" % (path, e))
            return self.send_json({"error": str(e)}, 500)
        self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        if not self.host_ok():
            return self.send_json({"error": "bad host"}, 403)
        if self.headers.get("X-NM") != "1":
            return self.send_json({"error": "bad request"}, 400)
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(min(n, 65536)) or b"{}")
        except Exception:
            return self.send_json({"error": "bad json"}, 400)
        path = self.path.split("?")[0]
        if path == "/api/login":
            time.sleep(0.8)
            if check_pw(str(body.get("password", ""))):
                tok = secrets.token_hex(24)
                SESSIONS[tok] = time.time() + 8 * 3600
                return self.send_json({"ok": True}, cookie="nmsid=%s; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800" % tok)
            return self.send_json({"error": "Wrong password"}, 403)
        if path == "/api/logout":
            return self.send_json({"ok": True}, cookie="nmsid=; Max-Age=0; Path=/")
        if not self.authed():
            return self.send_json({"error": "login required"}, 401)
        fn = POST_ROUTES.get(path)
        if not fn:
            return self.send_json({"error": "not found"}, 404)
        try:
            self.send_json(fn(body))
        except (ValueError, ipaddress.AddressValueError, ipaddress.NetmaskValueError) as e:
            self.send_json({"error": str(e)}, 400)
        except Exception as e:
            log_err("%s: %s" % (path, e))
            self.send_json({"error": str(e)}, 500)


def main():
    if "--set-password" in sys.argv:
        pw = os.environ.get("NM_PASSWORD") or getpass.getpass("Choose a password for the web panel: ")
        if len(pw) < 6:
            print("Password needs at least 6 characters.")
            sys.exit(1)
        set_pw(pw)
        print("Password saved.")
        return
    c = load_cfg()
    if "pw_hash" not in c:
        print("No password yet. Run: python3 server.py --set-password")
        sys.exit(1)
    host = "0.0.0.0" if c["lan"] else "127.0.0.1"
    srv = ThreadingHTTPServer((host, c["port"]), H)
    print("Network Manager on http://%s:%d" % (host, c["port"]), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
