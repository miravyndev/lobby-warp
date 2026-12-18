#!/usr/bin/env python3
"""Offline checks for the pipeline's pure parts. Runs before the network scan."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import page  # noqa: E402
from colos import flag_emoji  # noqa: E402
from pipeline import (  # noqa: E402
    build_endpoints,
    clash_config,
    parse_trace,
    parse_wgcf_profile,
    render_clean_ips,
    singbox_config,
)

SAMPLE_PROFILE = """[Interface]
PrivateKey = AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=
Address = 172.16.0.2/32, 2606:4700:110:8a36:df92:102a:9602:fa18/128
DNS = 1.1.1.1
MTU = 1280
[Peer]
PublicKey = bmXOC+F1FxEMF9dyiK2H5/1SUtzH0JuVo51h2wPfgyo=
AllowedIPs = 0.0.0.0/0, ::/0
Endpoint = engage.cloudflareclient.com:2408
"""


def main() -> None:
    assert flag_emoji("DE") == "🇩🇪"
    assert flag_emoji("xx") == "🌐"

    account = parse_wgcf_profile(SAMPLE_PROFILE)
    assert account["private_key"].startswith("AAAA")
    assert account["address_v4"] == "172.16.0.2/32"
    assert account["address_v6"].endswith("/128")
    assert account["peer_public_key"].startswith("bmXOC")

    fields = parse_trace("ip=1.2.3.4\ncolo=IAD\ntls=TLSv1.3\nhttp=http/2\nloc=US\n")
    assert fields["colo"] == "IAD" and fields["tls"] == "TLSv1.3"

    colo_map = {"IAD": {"cc": "US", "city": "Ashburn", "country": "United States"}}
    working = [{
        "ip": "162.159.192.7", "colo": "IAD", "exit_colo": "IAD",
        "probe_ms": 42, "exit_ip": "104.28.0.1", "warp": "on",
    }]
    endpoints = build_endpoints(working, colo_map)
    assert len(endpoints) == 1
    assert endpoints[0]["name"] == "The Lobby | لابی | 🇺🇸 US | 162.159.192.7"

    for mode in ("plain", "ir-stream", "youtube-noads", "max"):
        sb = singbox_config(account, endpoints, mode)
        blob = json.dumps(sb, ensure_ascii=False)
        assert "wireguard" in blob and endpoints[0]["name"] in blob
        rules = sb["route"]["rules"]
        if mode in ("ir-stream", "max"):
            assert any("filimo.com" in r.get("domain_suffix", []) for r in rules)
        if mode in ("youtube-noads", "max"):
            assert any("doubleclick.net" in r.get("domain_suffix", []) for r in rules)
        yml = clash_config(account, endpoints, mode)
        assert "type: wireguard" in yml and "MATCH,PROXY" in yml
        if mode in ("ir-stream", "max"):
            assert "DOMAIN-SUFFIX,filimo.com,DIRECT" in yml
        if mode in ("youtube-noads", "max"):
            assert "DOMAIN-SUFFIX,doubleclick.net,REJECT" in yml

    clean = render_clean_ips(
        [{"ip": "162.159.192.7", "colo": "IAD", "tls": "TLSv1.3", "latency_ms": 30}],
        colo_map,
    )
    assert "162.159.192.7:2408" in clean and "🇺🇸 US" in clean

    status = {
        "ok": True,
        "generated_at": "2026-12-18T09:00:00Z",
        "generated_at_tehran": "2026-12-18 12:30",
        "runner": {"country": "US", "colo": "IAD", "ip": "1.2.3.4"},
        "scan": {"candidates": 10, "tls_ok": 8, "colos": ["IAD"]},
        "verify": {"tested": 2, "alive": 1},
        "published": {"count": 1, "countries": {"US": 1}, "endpoints": endpoints},
        "warp": {"registered": True, "status": "on"},
        "variants": [],
    }
    html = page.render(status)
    assert "The Lobby" in html and "162.159.192.7" in html and "Made" not in html
    degraded = dict(status, ok=False, error="boom", published={"count": 0, "countries": {}, "endpoints": []})
    assert "boom" in page.render(degraded)

    print("selftest ok")


if __name__ == "__main__":
    main()
