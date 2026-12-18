# Notice

This repository is an independent project under **The Lobby | لابی**. It is not
affiliated with, endorsed by, or sponsored by Cloudflare, Inc.

- Cloudflare WARP registration is performed by [wgcf](https://github.com/ViRb3/wgcf)
  (MIT), used as an unmodified release binary pinned by SHA-256.
- Config validation and tunnel verification use [sing-box](https://github.com/SagerNet/sing-box)
  (GPL-3.0-or-later), used as an unmodified release binary pinned by SHA-256. The
  generated subscription configs are ordinary configuration data and do not
  include sing-box code.
- The Clash/mihomo subscription output targets the config format of
  [mihomo](https://github.com/MetaCubeX/mihomo) (GPL-3.0).
- Cloudflare colo code to city/country metadata is fetched at run time from
  public community datasets
  [Netrvin/cloudflare-colo-list](https://github.com/Netrvin/cloudflare-colo-list)
  and
  [LufsX/Cloudflare-Data-Center-IATA-Code-list](https://github.com/LufsX/Cloudflare-Data-Center-IATA-Code-list),
  with a small built-in fallback.
- Iranian streaming domains (Filimo, Namava, Gap Film) and the YouTube ad hosts
  are listed only as routing rules for the user's own traffic; no affiliation
  with those services is implied.
- Cloudflare, Cloudflare WARP and 1.1.1.1 are trademarks of Cloudflare, Inc.
  Using WARP is subject to Cloudflare's terms of service.
