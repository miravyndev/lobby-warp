#!/usr/bin/env python3
"""The Lobby WARP pipeline.

1. Registers a free Cloudflare WARP device with wgcf (WireGuard key pair +
   peer public key).
2. Scans Cloudflare edge IPs for clean ones: TLS with a real Cloudflare
   certificate (SNI cloudflare.com) to /cdn-cgi/trace, measured latency and
   the colo that answered.
3. Tunnel-tests the best candidates: starts sing-box with a WireGuard
   endpoint pointing at the candidate IP, probes generate_204 through the
   tunnel and reads the WARP exit from /cdn-cgi/trace.
4. Publishes branded sing-box JSON and mihomo/Clash YAML subscriptions,
   plus a plain endpoint list, status JSON and a bilingual landing page.

Only endpoints that pass the real tunnel probe are published. If nothing
passes, existing subscriptions stay untouched and the run records why.
"""

from __future__ import annotations

import base64
import concurrent.futures
import datetime as dt
import ipaddress
import json
import os
import random
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import page  # noqa: E402
from colos import flag_emoji, load_colo_map  # noqa: E402
from config import (  # noqa: E402
    BRAND,
    CF_IPV4_URL,
    GENERAL_SAMPLES,
    HOSTS_PER_WARP_RANGE,
    IR_STREAM_DOMAINS,
    MAX_PER_COLO_PUBLISHED,
    MAX_PER_COLO_TEST,
    MAX_PUBLISHED,
    MAX_TESTED,
    PAGES_URL,
    PROBE_URL,
    RAW_BASE,
    TRACE_TIMEOUT,
    TRACE_URL,
    TRACE_WORKERS,
    TUNNEL_PROBE_TIMEOUT,
    TUNNEL_WORKERS,
    URLTEST_URL,
    VARIANTS,
    WARP_PORT,
    WARP_RANGES,
    YOUTUBE_ADS_DOMAINS,
)

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "bin"
TMP = ROOT / "tmp"
SUB = ROOT / "sub"
DOCS = ROOT / "docs"


def log(msg: str) -> None:
    print(f"[lobby-warp] {msg}", flush=True)


# --------------------------------------------------------------------------
# HTTP helpers
# --------------------------------------------------------------------------

def fetch_text(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "lobby-warp/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def parse_trace(body: str) -> dict:
    fields = {}
    for line in body.splitlines():
        line = line.strip()
        if "=" in line:
            k, v = line.split("=", 1)
            if re.fullmatch(r"[a-z_]+", k):
                fields[k] = v
    return fields


def runner_info() -> dict:
    try:
        r = subprocess.run(
            ["curl", "-sS", "--max-time", "8", TRACE_URL],
            capture_output=True, text=True, timeout=12,
        )
        if r.returncode == 0 and "=" in r.stdout:
            f = parse_trace(r.stdout)
            return {"ip": f.get("ip", ""), "colo": f.get("colo", ""), "country": f.get("loc", "")}
    except Exception:
        pass
    return {"ip": "", "colo": "", "country": ""}


# --------------------------------------------------------------------------
# WARP registration (wgcf)
# --------------------------------------------------------------------------

def parse_wgcf_profile(text: str) -> dict:
    kv = {}
    section = ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip().lower()
            continue
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        kv[(section, k.strip())] = v.strip()
    priv = kv.get(("interface", "PrivateKey"), "")
    pub = kv.get(("peer", "PublicKey"), "")
    addr = kv.get(("interface", "Address"), "")
    addrs = [a.strip() for a in addr.split(",") if a.strip()]
    v4 = next((a for a in addrs if ":" not in a), "")
    v6 = next((a for a in addrs if ":" in a), "")
    if not priv or not pub or not v4:
        raise RuntimeError("could not parse the WireGuard profile wgcf generated")
    return {
        "private_key": priv,
        "peer_public_key": pub,
        "address_v4": v4 if "/" in v4 else v4 + "/32",
        "address_v6": (v6 if "/" in v6 else v6 + "/128") if v6 else "",
    }


def fetch_reserved(work: Path) -> list[int] | None:
    """WARP routes sessions with 3 reserved bytes derived from the device's
    client_id. wgcf does not put them in its profile, so try to read them from
    the registration; when unavailable the tunnel is tested without them."""
    toml = work / "wgcf-account.toml"
    if not toml.exists():
        return None
    values = {}
    for line in toml.read_text().splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip().strip('"')
    device_id = values.get("device_id", "")
    token = values.get("access_token", "")
    if not device_id or not token:
        return None
    url = f"https://api.cloudflareclient.com/v0a5641/reg/{device_id}"
    try:
        r = subprocess.run(
            [
                "curl", "-sS", "--max-time", "15", "--tls-max", "1.2",
                "-H", "User-Agent: 1.1.1.1/6.38.9-5641 (Android 16.0.0)",
                "-H", "CF-Client-Version: a-6.38.9-5641",
                "-H", f"Authorization: Bearer {token}",
                url,
            ],
            capture_output=True, text=True, timeout=20,
        )
        if r.returncode != 0:
            return None
        data = json.loads(r.stdout)
        client_id = (((data.get("config") or {}).get("client_id")) or "").strip()
        if not client_id:
            return None
        raw = base64.b64decode(client_id + "=" * (-len(client_id) % 4))
        if len(raw) < 3:
            return None
        return [int(b) for b in raw[:3]]
    except Exception:
        return None


def register_warp() -> dict:
    work = TMP / f"warp-{os.getpid()}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    wgcf = str(BIN / "wgcf")
    r = subprocess.run(
        [wgcf, "register", "--accept-tos"],
        cwd=work, capture_output=True, text=True, timeout=120,
    )
    if r.returncode != 0:
        tail = (r.stderr or r.stdout).strip()[-500:]
        raise RuntimeError(f"wgcf register exited {r.returncode}: {tail}")
    profile = work / "wgcf-profile.conf"
    r = subprocess.run(
        [wgcf, "generate", "--profile", str(profile)],
        cwd=work, capture_output=True, text=True, timeout=120,
    )
    if r.returncode != 0 or not profile.exists():
        tail = (r.stderr or r.stdout).strip()[-500:]
        raise RuntimeError(f"wgcf generate exited {r.returncode}: {tail}")
    account = parse_wgcf_profile(profile.read_text())
    account["reserved"] = fetch_reserved(work)
    return account


# --------------------------------------------------------------------------
# Edge scanning
# --------------------------------------------------------------------------

def cloudflare_cidrs() -> list[str]:
    try:
        text = fetch_text(CF_IPV4_URL, timeout=20)
        cidrs = [l.strip() for l in text.splitlines() if "/" in l and ":" not in l]
        if cidrs:
            return cidrs
    except Exception as e:
        log(f"could not fetch Cloudflare IPv4 ranges ({e}); using the built-in WARP ranges only")
    return []


def sample_candidates(rng: random.Random, cf_cidrs: list[str]) -> list[str]:
    ips: list[str] = []
    seen: set[str] = set()

    def add(ip: str) -> None:
        if ip not in seen:
            seen.add(ip)
            ips.append(ip)

    for cidr in WARP_RANGES:
        net = ipaddress.ip_network(cidr)
        hosts = list(net.hosts())
        add(str(hosts[0]))
        for h in rng.sample(hosts, min(HOSTS_PER_WARP_RANGE, len(hosts))):
            add(str(h))

    pool = [ipaddress.ip_network(c) for c in cf_cidrs if "/" in c]
    for _ in range(GENERAL_SAMPLES):
        if not pool:
            break
        net = rng.choice(pool)
        if net.num_addresses <= 2:
            continue
        n = rng.randrange(int(net.network_address) + 1, int(net.broadcast_address))
        add(str(ipaddress.ip_address(n)))
    return ips


def probe_trace(ip: str):
    """TLS handshake with a genuine Cloudflare certificate (SNI cloudflare.com)
    against this edge IP, then /cdn-cgi/trace. Returns colo + timings."""
    cmd = [
        "curl", "-sS", "--max-time", str(TRACE_TIMEOUT),
        "--connect-to", f"cloudflare.com:443:{ip}:443",
        "-w", "\n__META__ %{http_code} %{time_total} %{time_appconnect}",
        TRACE_URL,
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=TRACE_TIMEOUT + 4)
    except Exception:
        return None
    if r.returncode != 0 or "__META__" not in r.stdout:
        return None
    body, meta = r.stdout.rsplit("__META__", 1)
    parts = meta.split()
    if len(parts) < 3:
        return None
    try:
        code = int(parts[0])
        total = float(parts[1])
        connect = float(parts[2])
    except ValueError:
        return None
    if code != 200:
        return None
    fields = parse_trace(body)
    colo = fields.get("colo", "")
    tls = fields.get("tls", "")
    if len(colo) != 3 or not tls.startswith("TLS"):
        return None
    return {
        "ip": ip,
        "colo": colo,
        "tls": tls,
        "latency_ms": max(1, int(total * 1000)),
        "connect_ms": max(1, int(connect * 1000)),
    }


def scan_candidates(candidates: list[str]) -> list[dict]:
    with concurrent.futures.ThreadPoolExecutor(max_workers=TRACE_WORKERS) as ex:
        results = list(ex.map(probe_trace, candidates))
    return [r for r in results if r]


def select_for_test(probed: list[dict]) -> list[dict]:
    by_colo: dict[str, list[dict]] = {}
    for row in probed:
        by_colo.setdefault(row["colo"], []).append(row)
    picked: list[dict] = []
    for rows in by_colo.values():
        rows.sort(key=lambda x: x["latency_ms"])
        picked.extend(rows[:MAX_PER_COLO_TEST])
    picked.sort(key=lambda x: x["latency_ms"])
    return picked[:MAX_TESTED]


# --------------------------------------------------------------------------
# Tunnel verification
# --------------------------------------------------------------------------

def tunnel_test_config(account: dict, ip: str, port: int) -> dict:
    addresses = [account["address_v4"]]
    if account["address_v6"]:
        addresses.append(account["address_v6"])
    peer = {
        "address": ip, "port": WARP_PORT,
        "public_key": account["peer_public_key"],
        "allowed_ips": ["0.0.0.0/0", "::/0"],
        "persistent_keepalive_interval": 25,
    }
    if account.get("reserved"):
        peer["reserved"] = account["reserved"]
    return {
        "log": {"level": "error"},
        "inbounds": [{
            "type": "mixed", "tag": "in",
            "listen": "127.0.0.1", "listen_port": port,
        }],
        "endpoints": [{
            "type": "wireguard", "tag": "wg", "mtu": 1280,
            "address": addresses,
            "private_key": account["private_key"],
            "peers": [peer],
        }],
        "route": {"auto_detect_interface": True, "final": "wg"},
    }


def wait_port(port: int, timeout: float = 4.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                return True
        except OSError:
            time.sleep(0.1)
    return False


def curl_via_socks(port: int, url: str, timeout: int = TUNNEL_PROBE_TIMEOUT):
    cmd = [
        "curl", "-sS", "--max-time", str(timeout),
        "-x", f"socks5h://127.0.0.1:{port}",
        "-w", "\n__META__ %{http_code} %{time_total}",
        url,
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 4)
    except Exception:
        return None
    if r.returncode != 0 or "__META__" not in r.stdout:
        return None
    body, meta = r.stdout.rsplit("__META__", 1)
    parts = meta.split()
    if len(parts) < 2:
        return None
    try:
        return {"code": int(parts[0]), "ms": int(float(parts[1]) * 1000), "body": body}
    except ValueError:
        return None


def verify_one(account: dict, cand: dict, port: int):
    cfg_path = TMP / f"verify-{port}.json"
    cfg_path.write_text(json.dumps(tunnel_test_config(account, cand["ip"], port)))
    proc = subprocess.Popen(
        [str(BIN / "sing-box"), "run", "-c", str(cfg_path)],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
    )
    try:
        if not wait_port(port, 4.0):
            err = ""
            if proc.poll() is not None and proc.stderr is not None:
                err = (proc.stderr.read() or "").strip()[-300:]
            log(f"  {cand['ip']} sing-box did not open the proxy port: {err}")
            return None
        probe = curl_via_socks(port, PROBE_URL)
        if not probe or probe["code"] != 204:
            return None
        trace = curl_via_socks(port, TRACE_URL)
        if not trace or trace["code"] != 200:
            return None
        fields = parse_trace(trace["body"])
        warp = fields.get("warp", "")
        if warp not in ("on", "plus"):
            return None
        out = dict(cand)
        out.update({
            "probe_ms": max(1, probe["ms"]),
            "exit_ip": fields.get("ip", ""),
            "exit_colo": fields.get("colo", cand["colo"]),
            "warp": warp,
        })
        return out
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3)
        if proc.stderr is not None:
            proc.stderr.close()


def verify_all(account: dict, candidates: list[dict]) -> list[dict]:
    results: list[dict | None] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=TUNNEL_WORKERS) as ex:
        futures = {
            ex.submit(verify_one, account, cand, 21000 + i): cand
            for i, cand in enumerate(candidates)
        }
        for fut in concurrent.futures.as_completed(futures):
            cand = futures[fut]
            try:
                res = fut.result()
            except Exception as e:
                log(f"  {cand['ip']} tunnel test crashed: {e}")
                res = None
            if res:
                log(f"  alive {cand['ip']} colo={res['exit_colo']} exit={res['exit_ip']} "
                    f"probe={res['probe_ms']}ms warp={res['warp']}")
            results.append(res)
    return [r for r in results if r]


# --------------------------------------------------------------------------
# Rendering subscriptions
# --------------------------------------------------------------------------

def build_endpoints(working: list[dict], colo_map: dict) -> list[dict]:
    by_colo: dict[str, list[dict]] = {}
    for w in working:
        by_colo.setdefault(w["colo"], []).append(w)
    rows: list[dict] = []
    for items in by_colo.values():
        items.sort(key=lambda x: x["probe_ms"])
        rows.extend(items[:MAX_PER_COLO_PUBLISHED])
    rows.sort(key=lambda x: x["probe_ms"])
    rows = rows[:MAX_PUBLISHED]
    out = []
    for w in rows:
        colo = w.get("exit_colo") or w["colo"]
        info = colo_map.get(colo) or colo_map.get(w["colo"]) or {}
        cc = (info.get("cc") or "").upper()
        if len(cc) != 2:
            cc = "XX"
        out.append({
            "name": f"{BRAND} | {flag_emoji(cc)} {cc} | {w['ip']}",
            "cc": cc,
            "country": info.get("country") or cc,
            "city": info.get("city") or "",
            "colo": colo,
            "ip": w["ip"],
            "port": WARP_PORT,
            "latency_ms": w["probe_ms"],
            "exit_ip": w["exit_ip"],
            "warp": w["warp"],
        })
    return out


def _rule_domains(mode: str):
    direct = IR_STREAM_DOMAINS if mode in ("ir-stream", "max") else []
    reject = YOUTUBE_ADS_DOMAINS if mode in ("youtube-noads", "max") else []
    return direct, reject


def singbox_config(account: dict, endpoints: list[dict], mode: str) -> dict:
    addresses = [account["address_v4"]]
    if account["address_v6"]:
        addresses.append(account["address_v6"])
    eps = []
    tags = []
    for ep in endpoints:
        tags.append(ep["name"])
        peer = {
            "address": ep["ip"],
            "port": ep["port"],
            "public_key": account["peer_public_key"],
            "allowed_ips": ["0.0.0.0/0", "::/0"],
            "persistent_keepalive_interval": 25,
        }
        if account.get("reserved"):
            peer["reserved"] = account["reserved"]
        eps.append({
            "type": "wireguard",
            "tag": ep["name"],
            "mtu": 1280,
            "address": addresses,
            "private_key": account["private_key"],
            "peers": [peer],
        })
    outbounds = [
        {"type": "selector", "tag": "PROXY", "outbounds": ["AUTO"] + tags, "default": "AUTO"},
        {
            "type": "urltest", "tag": "AUTO", "outbounds": tags,
            "url": URLTEST_URL, "interval": "3m", "tolerance": 50,
        },
        {"type": "direct", "tag": "DIRECT"},
    ]
    rules = []
    direct, reject = _rule_domains(mode)
    if direct:
        rules.append({"domain_suffix": direct, "action": "route", "outbound": "DIRECT"})
    if reject:
        rules.append({"domain_suffix": reject, "action": "reject"})
    return {
        "log": {"level": "info", "timestamp": True},
        "inbounds": [{
            "type": "mixed", "tag": "mixed-in",
            "listen": "127.0.0.1", "listen_port": 2080,
        }],
        "endpoints": eps,
        "outbounds": outbounds,
        "route": {"auto_detect_interface": True, "final": "PROXY", "rules": rules},
    }


def _yq(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def clash_config(account: dict, endpoints: list[dict], mode: str) -> str:
    ip4 = account["address_v4"].split("/")[0]
    ip6 = account["address_v6"].split("/")[0] if account["address_v6"] else ""
    lines = [
        "# The Lobby | لابی — generated every hour. Do not edit; subscribe to the URL instead.",
        "mixed-port: 7890",
        "allow-lan: false",
        "mode: rule",
        "log-level: info",
        "proxies:",
    ]
    for ep in endpoints:
        lines.append(f"  - name: {_yq(ep['name'])}")
        lines.append("    type: wireguard")
        lines.append(f"    server: {ep['ip']}")
        lines.append(f"    port: {ep['port']}")
        lines.append(f"    ip: {_yq(ip4)}")
        if ip6:
            lines.append(f"    ipv6: {_yq(ip6)}")
        lines.append(f"    private-key: {_yq(account['private_key'])}")
        lines.append(f"    public-key: {_yq(account['peer_public_key'])}")
        if account.get("reserved"):
            res = ", ".join(str(b) for b in account["reserved"])
            lines.append(f"    reserved: [{res}]")
        lines.append("    udp: true")
        lines.append("    mtu: 1280")
        lines.append("    persistent-keepalive: 25")
    names = [ep["name"] for ep in endpoints]
    lines += ["proxy-groups:", '  - name: "PROXY"', "    type: select", "    proxies:", '      - "AUTO"']
    for n in names:
        lines.append(f"      - {_yq(n)}")
    lines += [
        '  - name: "AUTO"',
        "    type: url-test",
        f"    url: {_yq(URLTEST_URL)}",
        "    interval: 300",
        "    tolerance: 50",
        "    proxies:",
    ]
    for n in names:
        lines.append(f"      - {_yq(n)}")
    lines.append("rules:")
    direct, reject = _rule_domains(mode)
    for d in direct:
        lines.append(f"  - DOMAIN-SUFFIX,{d},DIRECT")
    for d in reject:
        lines.append(f"  - DOMAIN-SUFFIX,{d},REJECT")
    lines.append("  - MATCH,PROXY")
    return "\n".join(lines) + "\n"


def render_clean_ips(probed: list[dict], colo_map: dict) -> str:
    by_colo: dict[str, list[dict]] = {}
    for row in probed:
        by_colo.setdefault(row["colo"], []).append(row)
    lines = [
        "# The Lobby | لابی — clean Cloudflare edge IPs seen by this scan.",
        "# These answered TLS (SNI cloudflare.com) and /cdn-cgi/trace.",
        "# Format: ip:2408  # flag CC city colo tls latency",
    ]
    for colo in sorted(by_colo, key=lambda c: min(r["latency_ms"] for r in by_colo[c])):
        rows = sorted(by_colo[colo], key=lambda r: r["latency_ms"])[:6]
        info = colo_map.get(colo) or {}
        cc = (info.get("cc") or "XX").upper()
        city = info.get("city") or ""
        for row in rows:
            lines.append(
                f"{row['ip']}:{WARP_PORT}  # {flag_emoji(cc)} {cc} {city} {colo} {row['tls']} {row['latency_ms']}ms"
            )
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# Publishing
# --------------------------------------------------------------------------

def write_both(name: str, content: str) -> None:
    for base in (SUB, DOCS / "sub"):
        base.mkdir(parents=True, exist_ok=True)
        (base / name).write_text(content, encoding="utf-8")


def publish_subs(account: dict, endpoints: list[dict]) -> list[dict]:
    sing_files = []
    for variant in VARIANTS:
        mode = variant["mode"]
        vid = variant["id"]
        sb = singbox_config(account, endpoints, mode)
        sb_name = f"{vid}.singbox.json"
        write_both(sb_name, json.dumps(sb, ensure_ascii=False, indent=2) + "\n")
        sing_files.append(SUB / sb_name)
        cl_name = f"{vid}.clash.yaml"
        write_both(cl_name, clash_config(account, endpoints, mode))
    # Validate every sing-box config with the real sing-box binary.
    for path in sing_files:
        r = subprocess.run(
            [str(BIN / "sing-box"), "check", "-c", str(path)],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode != 0:
            raise RuntimeError(
                f"sing-box check rejected {path.name}: {(r.stderr or r.stdout).strip()[-400:]}"
            )
    # Validate the Clash YAML parses when PyYAML is present (it is on the runner).
    try:
        import yaml  # type: ignore
    except Exception:
        yaml = None
    if yaml is not None:
        for variant in VARIANTS:
            path = SUB / f"{variant['id']}.clash.yaml"
            doc = yaml.safe_load(path.read_text(encoding="utf-8"))
            if not doc or "proxies" not in doc or "proxy-groups" not in doc or "rules" not in doc:
                raise RuntimeError(f"generated Clash config {path.name} is missing sections")
    subs = []
    for variant in VARIANTS:
        subs.append({
            "id": variant["id"],
            "title_fa": variant["title_fa"],
            "title_en": variant["title_en"],
            "desc_fa": variant["desc_fa"],
            "desc_en": variant["desc_en"],
            "singbox_url": f"{RAW_BASE}/sub/{variant['id']}.singbox.json",
            "clash_url": f"{RAW_BASE}/sub/{variant['id']}.clash.yaml",
        })
    return subs


def main() -> int:
    started = time.time()
    now = dt.datetime.now(dt.timezone.utc)
    TMP.mkdir(exist_ok=True)
    SUB.mkdir(exist_ok=True)
    DOCS.mkdir(exist_ok=True)

    rng = random.Random(int(now.timestamp()))
    colo_map = load_colo_map()
    log(f"colo map: {len(colo_map)} codes")
    runner = runner_info()
    log(f"runner: loc={runner['country']} colo={runner['colo']} ip={runner['ip']}")

    candidates = sample_candidates(rng, cloudflare_cidrs())
    log(f"probing {len(candidates)} candidate edge IPs over TLS ...")
    probed = scan_candidates(candidates)
    colos = sorted({p["colo"] for p in probed})
    log(f"trace ok: {len(probed)} IPs in {len(colos)} colos ({', '.join(colos[:20])})")

    clean_txt = render_clean_ips(probed, colo_map)
    write_both("clean-ips.txt", clean_txt)

    account = None
    working: list[dict] = []
    tested_n = 0
    error = None
    try:
        account = register_warp()
        log(f"WARP device registered; peer key {account['peer_public_key'][:14]}... "
            f"reserved={account.get('reserved')}")
        picked = select_for_test(probed)
        tested_n = len(picked)
        log(f"tunnel-testing {tested_n} endpoints through sing-box ...")
        working = verify_all(account, picked)
        log(f"alive through the tunnel: {len(working)}")
    except Exception as e:  # noqa: BLE001
        error = f"{type(e).__name__}: {e}"
        log(f"ERROR: {error}")

    base_status = {
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generated_at_tehran": (now + dt.timedelta(hours=3, minutes=30)).strftime("%Y-%m-%d %H:%M"),
        "runner": runner,
        "scan": {
            "candidates": len(candidates),
            "tls_ok": len(probed),
            "colos": colos,
        },
        "verify": {"tested": tested_n, "alive": len(working)},
        "pages_url": PAGES_URL,
        "repo": "https://github.com/miravyndev/lobby-warp",
        "limits_note": (
            "Cloudflare WARP is anycast: the exit is the Cloudflare data center nearest to the "
            "machine that runs this workflow. GitHub's hosted runners are in the United States, "
            "so today's exits are US colos; every label comes from the colo the probe really "
            "reached. Run the workflow from a runner in another country to publish that country. "
            "Cloudflare has no edge in Iran, so the Iran variant routes Iranian streaming domains "
            "direct instead of through an Iranian exit."
        ),
    }

    if working and account is not None:
        try:
            endpoints = build_endpoints(working, colo_map)
            subs = publish_subs(account, endpoints)
        except Exception as e:  # noqa: BLE001
            error = f"{type(e).__name__}: {e}"
            log(f"ERROR while publishing: {error}")
            endpoints, subs = [], []
        if endpoints:
            countries: dict[str, int] = {}
            for ep in endpoints:
                countries[ep["cc"]] = countries.get(ep["cc"], 0) + 1
            status = {
                "ok": True,
                **base_status,
                "duration_s": round(time.time() - started, 1),
                "published": {
                    "count": len(endpoints),
                    "countries": countries,
                    "endpoints": endpoints,
                },
                "warp": {
                    "registered": True,
                    "status": working[0].get("warp", "on"),
                    "exit_ips": sorted({w["exit_ip"] for w in working}),
                },
                "variants": subs,
            }
            write_both("endpoints.json", json.dumps({
                "generated_at": status["generated_at"],
                "brand": BRAND,
                "endpoints": endpoints,
            }, ensure_ascii=False, indent=2) + "\n")
            write_both("status.json", json.dumps(status, ensure_ascii=False, indent=2) + "\n")
            (DOCS / "index.html").write_text(page.render(status), encoding="utf-8")
            log(f"published {len(endpoints)} endpoints from {len(countries)} countries: {countries}")
            return 0
        if error is None:
            error = "no endpoint passed the tunnel probe"

    # Degraded run: keep existing subscriptions untouched, record why.
    status = {
        "ok": False,
        "error": error or "no endpoint passed the tunnel probe",
        **base_status,
        "duration_s": round(time.time() - started, 1),
        "published": {"count": 0, "countries": {}, "endpoints": []},
        "warp": {"registered": account is not None, "status": None},
        "variants": [],
    }
    write_both("status.json", json.dumps(status, ensure_ascii=False, indent=2) + "\n")
    (DOCS / "index.html").write_text(page.render(status), encoding="utf-8")
    log(f"degraded run: {status['error']} — existing subscriptions were left untouched")
    return 1


if __name__ == "__main__":
    sys.exit(main())
