#!/usr/bin/env python3
"""Merge reviewed public-facing HLS candidates; never copy media or bypass restrictions."""
import argparse
import concurrent.futures
import datetime
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parent
EPG = "https://i.mjh.nz/au/Melbourne/epg.xml.gz"
SOURCES = {
    "au": ("01 Australia - Melbourne", "https://i.mjh.nz/au/Melbourne/raw-tv.m3u8"),
    "cn": ("02 中国大陆", "https://iptv-org.github.io/iptv/countries/cn.m3u"),
    "hk": ("03 香港", "https://iptv-org.github.io/iptv/countries/hk.m3u"),
    "tw": ("04 台湾", "https://iptv-org.github.io/iptv/countries/tw.m3u"),
}
# Exact channel IDs (without @feed suffix for iptv-org) and host suffixes.
# This is a provenance filter, not a grant of copyright or geographic rights.
AU = {x: ("i.mjh.nz", "c.mjh.nz") for x in (
    "mjh-seven-mel", "mjh-7two-mel", "mjh-7mate-mel", "mjh-7flix-mel",
    "mjh-abc-vic", "mjh-10-vic", "mjh-10bold-vic", "mjh-10peach-vic",
    "mjh-10shake-vic", "mjh-c31", "mjh-abc-kids", "mjh-abc-tv-plus",
    "mjh-abc-me", "mjh-abc-news", "mjh-sbs-sbst", "mjh-sbs-2syd",
    "mjh-sbs-3syd", "mjh-sbs-5nsw", "mjh-sbs-4syd", "mjh-7bravo-fast",
)}
CN = {
    "CCTVPlus1.cn": ("cctvplus.com",), "CCTVPlus2.cn": ("cctvplus.com",),
    "GuangzhouTV.cn": ("gztv.com",), "GuizhouTV.cn": ("gzstv.com",),
    "ShenzhenSatelliteTV.cn": ("sztv.com.cn",), "ZhejiangInternationalChannel.cn": ("cztv.com",),
    "ZhejiangChildrensChannel.cn": ("cztv.com",), "ZhejiangEconomicChannel.cn": ("cztv.com",),
    "ZhejiangEducationTechnologyChannel.cn": ("cztv.com",), "ZhejiangMinshengLeisure.cn": ("cztv.com",),
    "QianjiangChannel.cn": ("cztv.com",), "DongguanComprehensiveNewsChannel.cn": ("sun0769.com",),
    "JiangxiChildrensChannel.cn": ("jxtvcn.com.cn",), "JiangxiCityChannel.cn": ("jxtvcn.com.cn",),
    "JiangxiEconomyLifeChannel.cn": ("jxtvcn.com.cn",), "JiangxiMovieChannel.cn": ("jxtvcn.com.cn",),
    "JiangxiPublicAgricultureChannel.cn": ("jxtvcn.com.cn",), "NanchangNewsGeneralistChannel.cn": ("jxtvcn.com.cn",),
    "JilinCityChannel.cn": ("jilintv.cn",), "JilinLifestyleChannel.cn": ("jilintv.cn",),
    "JilinMovieChannel.cn": ("jilintv.cn",), "JilinRuralChannel.cn": ("jilintv.cn",),
    "JingmenComprehensiveNewsChannel.cn": ("jmtv.com.cn",),
    "XizangTVTibetan.cn": ("vtibet.cn",), "YichangSanxiaGeneralChannel.cn": ("ycrmt.cn",),
    "YichangSanxiaTravelLifeChannel.cn": ("ycrmt.cn",),
}
HK = {f"RTHKTV{i}.hk": (f"rthktv{i}-live.akamaized.net",) for i in range(31,37)}
HK.update({"HOYTV.hk": ("hoytv-live-stream.hoy.tv",), "HOYInfotainment.hk": ("hoytv-live-stream.hoy.tv",),
           "HongKongInternationalBusinessChannel.hk": ("hoytv-live-stream.hoy.tv",)})
TW = {
    "DaAi1.tw": ("pulltv1.wanfudaluye.com",), "DaAi2.tw": ("pulltv2.wanfudaluye.com",),
    "GoodTV.tw": ("live.streamingfast.net",), "Good2.tw": ("live.streamingfast.net",),
    "TaiwanIndigenousTV.tw": ("streamipcfapp.akamaized.net",),
    "IndigenousTV.tw": ("streamipcf.akamaized.net",),
    "DaliTV.tw": ("dalitv.com.tw",),
}
ALLOW = {"au": AU, "cn": CN, "hk": HK, "tw": TW}
ALIASES = {"TaiwanIndigenousTV.tw": "IndigenousTV.tw"}
MAX_PLAYLIST = 5_000_000

def read_url(url, limit, timeout=18):
    req = Request(url, headers={"User-Agent": "PublicPlaylistChecker/1.0", "Accept": "*/*"})
    with urlopen(req, timeout=timeout) as resp:
        return resp.read(limit), resp.status, resp.geturl()

def parse(raw):
    if not raw.lstrip("\ufeff \r\n").startswith("#EXTM3U"):
        raise ValueError("Not an extended M3U playlist")
    current = None
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("#EXTINF:"):
            current = line
        elif line and not line.startswith("#"):
            if current:
                # Separate at first comma outside quoted attribute values.
                match = re.match(r'^(#EXTINF:(?:[^",]|"[^"]*")*),(.*)$', current)
                if match:
                    yield match.group(1), match.group(2).strip(), line
            current = None

def select(region, raw):
    seen = set()
    for meta, name, url in parse(raw):
        id_match = re.search(r'\btvg-id="([^"]*)"', meta)
        if not id_match: continue
        cid = id_match.group(1).split("@")[0]
        hosts = ALLOW[region].get(cid, ())
        parsed = urlsplit(url)
        host = parsed.hostname or ""
        # Do not use IP mirrors, custom player directives, credentials, or header injection.
        if parsed.scheme not in ("http", "https") or parsed.username or parsed.password or "|" in url:
            continue
        if not any(host == h or host.endswith("." + h) for h in hosts): continue
        if ".m3u8" not in parsed.path.lower(): continue
        key = ALIASES.get(cid, cid)
        if key in seen: continue
        seen.add(key)
        meta = re.sub(r'\s+group-title="[^"]*"', "", meta).rstrip()
        group = SOURCES[region][0]
        yield {"region": region, "id": cid, "name": name, "url": url,
               "entry": f'{meta} group-title="{group}",{name}\n{url}',
               "geo_note": "Geo-blocked" in name}

def probe(ch):
    # Read HLS manifest text only, never download media segments.
    try:
        body, code, final = read_url(ch["url"], 128_000, 10)
        content = body.decode("utf-8-sig", errors="replace")
        if content.lstrip().startswith("#EXTM3U") and ("#EXT-X-STREAM-INF" in content or "#EXT-X-TARGETDURATION" in content):
            status = "manifest_ok"
        else:
            status = "not_hls_manifest"
        return {"status": status, "http": code, "final_host": urlsplit(final).hostname}
    except HTTPError as e:
        return {"status": "restricted_or_http_error", "http": e.code}
    except Exception as e:
        return {"status": "network_error", "detail": type(e).__name__}

def atomic_write(path, content):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(path)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input-dir", type=Path, help="Use downloaded au/cn/hk/tw.m3u for offline testing")
    ap.add_argument("--no-probe", action="store_true")
    ap.add_argument("--output-dir", type=Path, default=ROOT / "output")
    args = ap.parse_args()
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    report = {"checked_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "sources": {}, "channels": []}
    channels = []
    failed = False
    for region, (group, url) in SOURCES.items():
        try:
            if args.input_dir:
                raw = (args.input_dir / f"{region}.m3u").read_text(encoding="utf-8-sig")
                code = None
            else:
                data, code, _ = read_url(url, MAX_PLAYLIST + 1)
                if len(data) > MAX_PLAYLIST: raise ValueError("playlist too large")
                raw = data.decode("utf-8-sig")
            count = sum(1 for _ in parse(raw))
            selected = list(select(region, raw))
            if not selected: raise ValueError("No allowlisted channels; refusing to overwrite previous playlist")
            channels.extend(selected)
            report["sources"][region] = {"url": url, "http": code, "upstream_entries": count, "selected": len(selected)}
        except Exception as e:
            failed = True
            report["sources"][region] = {"url": url, "error": str(e)}
    if failed:
        atomic_write(out / "check-report.json", json.dumps(report, ensure_ascii=False, indent=2)+"\n")
        print("Source failure; prior M3U preserved.", file=sys.stderr)
        return 1
    if args.no_probe:
        checks = [{"status": "not_checked"} for _ in channels]
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
            checks = list(pool.map(probe, channels))
    for channel, check in zip(channels, checks):
        report["channels"].append({k:v for k,v in channel.items() if k not in ("entry", "url")} | check)
    # Do not remove entries on probe failure: cloud runner IP is not Melbourne,
    # local broadcasters can legitimately reject it. Region restrictions are respected.
    playlist = f'#EXTM3U x-tvg-url="{EPG}"\n' + "\n".join(c["entry"] for c in channels) + "\n"
    atomic_write(out / "combined.m3u", playlist)
    if not args.no_probe:
        passed = [c for c, check in zip(channels, checks) if check["status"] == "manifest_ok"]
        if passed:
            verified = f'#EXTM3U x-tvg-url="{EPG}"\n' + "\n".join(c["entry"] for c in passed) + "\n"
            atomic_write(out / "manifest-ok.m3u", verified)
        else:
            # No manifest succeeds on this runner; never publish an empty tested playlist.
            print("Warning: no manifest passed; previous manifest-ok.m3u retained.", file=sys.stderr)
    atomic_write(out / "check-report.json", json.dumps(report, ensure_ascii=False, indent=2)+"\n")
    print(json.dumps(report["sources"], ensure_ascii=False, indent=2))
    print(f"Generated {len(channels)} channel candidates; manifest success: {sum(c['status']=='manifest_ok' for c in checks)}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
