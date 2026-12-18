# The Lobby | لابی — WARP edge scanner & subscription publisher

A public repo that **generates its own proxy configs**. Every hour a GitHub Actions workflow scans Cloudflare's edge for clean IPs, registers a free Cloudflare WARP device, opens a real WireGuard tunnel through the best candidates, and publishes subscriptions branded **The Lobby | لابی** — only the endpoints that actually passed a live traffic probe make it into the files.

Nothing here is scraped from Telegram or copied from someone else's subscription. It's a small, readable pipeline you can audit, fork and run from anywhere.

**Landing page:** https://miravyndev.github.io/lobby-warp/
**Last run:** [`sub/status.json`](sub/status.json)

---

## Subscriptions

Everything lives under `sub/`, in two formats per variant: full **sing-box JSON** (works with sing-box and clients that import sing-box configs, including Derafsh) and **mihomo / Clash YAML**.

| Variant | What it does | sing-box | mihomo / Clash |
| --- | --- | --- | --- |
| **The Lobby** | All clean endpoints, automatic fastest pick | [`lobby.singbox.json`](https://raw.githubusercontent.com/miravyndev/lobby-warp/main/sub/lobby.singbox.json) | [`lobby.clash.yaml`](https://raw.githubusercontent.com/miravyndev/lobby-warp/main/sub/lobby.clash.yaml) |
| **Iran streaming direct** | Filimo, Namava and Gap Film go `DIRECT` (outside the tunnel); everything else through WARP | [`lobby-ir-stream.singbox.json`](https://raw.githubusercontent.com/miravyndev/lobby-warp/main/sub/lobby-ir-stream.singbox.json) | [`lobby-ir-stream.clash.yaml`](https://raw.githubusercontent.com/miravyndev/lobby-warp/main/sub/lobby-ir-stream.clash.yaml) |
| **YouTube no-ads** | Rejects Google/YouTube ad hosts at DNS level | [`lobby-youtube-noads.singbox.json`](https://raw.githubusercontent.com/miravyndev/lobby-warp/main/sub/lobby-youtube-noads.singbox.json) | [`lobby-youtube-noads.clash.yaml`](https://raw.githubusercontent.com/miravyndev/lobby-warp/main/sub/lobby-youtube-noads.clash.yaml) |
| **Max** | Iran streaming direct + YouTube ad blocking together | [`lobby-max.singbox.json`](https://raw.githubusercontent.com/miravyndev/lobby-warp/main/sub/lobby-max.singbox.json) | [`lobby-max.clash.yaml`](https://raw.githubusercontent.com/miravyndev/lobby-warp/main/sub/lobby-max.clash.yaml) |

Each endpoint carries the flag of the Cloudflare colo it actually reached, in the owner's format:

```
The Lobby | لابی | 🇺🇸 US | 188.114.96.1
```

The JSON files also include `AUTO` (a `urltest` group that picks the fastest endpoint every few minutes) and `PROXY` (a `selector` where you pick one endpoint yourself, defaulting to `AUTO`), plus a local mixed inbound on `127.0.0.1:2080`. The Clash files use a local mixed port of `7890` and the same two groups.

### Using the links

- **Derafsh** — add the subscription URL. Derafsh detects the format (Clash YAML or sing-box JSON) and chooses the right engine on its own.
- **sing-box** — save the `*.singbox.json` URL as your config, or run it directly: `sing-box run -c config.json`.
- **mihomo / Clash Meta** — add the `*.clash.yaml` URL as a proxy provider, or use it as the full config.

Subscriptions are plain files in this repo, so point your client at the `raw.githubusercontent.com` URL and refresh whenever you like. The workflow commits fresh files every hour; when nothing changed, it doesn't commit at all.

### Raw data for your own tooling

- [`sub/endpoints.json`](https://raw.githubusercontent.com/miravyndev/lobby-warp/main/sub/endpoints.json) — published endpoints with country code, city, colo, exit IP and probe latency.
- [`sub/clean-ips.txt`](https://raw.githubusercontent.com/miravyndev/lobby-warp/main/sub/clean-ips.txt) — every edge IP that answered a real TLS handshake and `/cdn-cgi/trace` this run, labelled by colo.
- [`sub/status.json`](https://raw.githubusercontent.com/miravyndev/lobby-warp/main/sub/status.json) — pipeline counters, runner location, and whether the run was healthy.

---

## How it works

One run of `scripts/pipeline.py` does four things:

1. **Register a WARP device.** [wgcf](https://github.com/ViRb3/wgcf) registers a free Cloudflare WARP device and writes a WireGuard profile (client key pair, peer public key, tunnel addresses). No Cloudflare account is needed.
2. **Scan edge IPs.** Around 250 candidates are sampled from the WARP endpoint ranges and Cloudflare's published IPv4 list. Each candidate gets a TLS handshake with a genuine Cloudflare certificate (`SNI cloudflare.com`, routed to the candidate IP with `curl --connect-to`) and a request to `/cdn-cgi/trace`. That gives the colo that answered, the TLS version and a latency number. Dead or unreachable IPs are dropped here.
3. **Tunnel-test the best ones.** For up to 18 low-latency candidates sing-box is started with a WireGuard endpoint pointing at that IP on port 2408 — up to ten per colo, so a scan that only reaches one country still tests a real spread. Through the local SOCKS port the pipeline fetches `http://cp.cloudflare.com/generate_204` (must return `204`) and `https://cloudflare.com/cdn-cgi/trace` (must report `warp=on` or `plus`). Only endpoints that pass both probes are kept.
4. **Publish.** Up to 12 verified endpoints, lowest probe latency first, are rendered into every variant. Before committing, each generated sing-box JSON is validated with `sing-box check -c`. If the YAML parser is available, the Clash files are parsed and checked for the required sections.

If registration or verification produces nothing usable, the run records the failure in `sub/status.json`, updates the landing page banner, leaves the existing subscriptions untouched and exits non-zero so the failure is visible in Actions.

### Repo layout

```
.github/workflows/update.yml   hourly schedule (:17) + manual dispatch, commits as github-actions[bot]
scripts/install_tools.sh       pinned sing-box 1.14.10 and wgcf 2.3.1, verified by SHA-256
scripts/pipeline.py            register → scan → tunnel-test → publish
scripts/page.py                bilingual landing page generator
scripts/colos.py               Cloudflare colo code → country (live dataset + built-in fallback)
scripts/config.py              ranges, limits, domains, variants
scripts/selftest.py            offline checks, run before every scan
sub/                           generated subscriptions and status
docs/                          GitHub Pages site (index.html + a copy of sub/)
```

---

## Countries, and the limits worth knowing

I'd rather be straight with you than promise magic.

- **WARP is anycast.** You can't pick an exit country the way you pick a VPS region; Cloudflare sends your WireGuard handshake to the data center closest to *you*. For the scanner that means closest to the machine running the workflow. GitHub's hosted `ubuntu-latest` runners are in the **United States**, so today's published endpoints are US colos — on the first green run all 181 reachable edges answered from `IAD`, and the endpoint that survived the tunnel probe reported exit `104.28.210.135` with `warp=on`. Every flag comes from the colo the probe really reached; nothing is guessed or faked.
- **Want another country?** Fork the repo and run the same workflow on a self-hosted runner (or any Linux box with `python3`, `curl` and outbound UDP) in that country. The scanner finds and labels that country's colos automatically. The target list from the original request — Albania, Turkey, Ukraine, China, Hong Kong, Brazil, Russia, USA, UK — is covered by the colo map, so whichever of those colos are reachable from your runner get published with the right flags.
- **No Iranian colo exists.** Cloudflare has no data center in Iran, so a true Iranian exit can't come from WARP. That's why the *Iran streaming* variant takes a different approach: Filimo, Namava and Gap Film domains (and their subdomains) are routed `DIRECT`, outside the tunnel, so they open over the user's own Iranian connection; all other traffic goes through WARP. A real Iranian exit for everything needs an actual server in Iran — no config generator can fake it.
- **YouTube ads are only partly removable this way.** Blocking `doubleclick.net`, `googleadservices.com`, `googlesyndication.com`, `googletagservices.com`, `adservice.google.com` and `ads.youtube.com` kills the third-party ad requests. YouTube also stitches ads in from its own domains server-side, and DNS/domain rules can't remove those.
- **One shared WARP key per run.** The subscription has to contain the WireGuard private key for clients to connect, so the key is public by design (as with every public WARP subscription). Each hourly run registers a fresh free WARP device; old keys keep working on Cloudflare's side, so refreshing the subscription swaps in the new key without a gap.
- **Free WARP is not a guarantee.** It's Cloudflare's free tier: no uptime promise, occasional throttling, shared exit IPs. Treat it as a light, fast, no-signup option, not a private VPN.
- **GitHub schedules can lag.** The cron asks for every hour at minute 17, but Actions sometimes queues scheduled runs a little late under load. A manual *Run workflow* from the Actions tab triggers it immediately.

---

## Running it yourself

```bash
# 1. One-time: install the pinned tools locally
bash scripts/install_tools.sh

# 2. Offline checks
python3 scripts/selftest.py

# 3. Full run (needs internet, outbound UDP 2408, about a minute)
python3 scripts/pipeline.py
```

In CI you only push the repo and enable Actions; the workflow installs its own tools and commits whatever changed under `sub/` and `docs/`.

To scan from another country, register a self-hosted runner on the repo and change `runs-on: ubuntu-latest` to your runner's label.

---

## Credits & disclaimer

Built with [wgcf](https://github.com/ViRb3/wgcf) for WARP registration, [sing-box](https://github.com/SagerNet/sing-box) for tunnel verification (and as a client target), and the [mihomo](https://github.com/MetaCubeX/mihomo) config format for the Clash side. Colo metadata comes from the public [Netrvin/cloudflare-colo-list](https://github.com/Netrvin/cloudflare-colo-list) and [LufsX/Cloudflare-Data-Center-IATA-Code-list](https://github.com/LufsX/Cloudflare-Data-Center-IATA-Code-list) datasets, with a built-in fallback.

This project is not affiliated with Cloudflare. "Cloudflare", "WARP" and "1.1.1.1" are trademarks of Cloudflare, Inc. Using WARP is subject to Cloudflare's terms of service — read them and decide for yourself.

Licensed under the MIT License. Made with ❤️ under **The Lobby | لابی**.
