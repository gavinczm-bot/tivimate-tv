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
# Reviewed FAST entries from Seven, 10/Pluto and SBS public free lineups.
AU_FAST = {x: ("i.mjh.nz", "c.mjh.nz") for x in (
    "mjh-bordersecurityaustralia-fast",
    "mjh-racing-fast",
    "mjh-7afl-fast",
    "mjh-cricketgold-fast",
    "mjh-livgolfreplays-fast",
    "mjh-redbull-tv",
    "mjh-ausbiz-fast",
    "mjh-hardcorepawn-fast",
    "mjh-racingwa-fast",
    "mjh-allsaints-fast",
    "mjh-mythbusters-fast",
    "mjh-travelaustralia-fast",
    "mjh-aircrashinvestigations-fast",
    "mjh-betterhomesandgardens-fast",
    "mjh-cas33-fast",
    "mjh-csicrimesceneinvestigation-fast",
    "mjh-mightymachines-fast",
    "mjh-cas21-fast",
    "mjh-onthecase-fast",
    "mjh-cas24-fast",
    "mjh-thechristmascollection-fast",
    "mjh-cas26-fast",
    "mjh-sonsanddaughters-fast",
    "mjh-waterrats-fast",
    "mjh-cas32-fast",
    "mjh-wtn-fast",
    "mjh-winnersnlosers-fast",
    "mjh-surveillancecentral-fast",
    "mjh-outbacktruckers-fast",
    "mjh-anglersparadise-fast",
    "mjh-truckinghell-fast",
    "mjh-judgejudy-fast",
    "mjh-all-starcinema-fast",
    "mjh-bluelight-fast",
    "mjh-medicalnrescue-fast",
    "mjh-blueheelers-fast",
    "mjh-kitchennightmares-fast",
    "mjh-acountrypractice-fast",
    "mjh-truecrimefiles-fast",
    "mjh-art-fast",
    "mjh-heki-fast",
    "mjh-belowdeckvault-fast",
    "mjh-etc-fast",
    "mjh-therealhousewivesvault-fast",
    "mjh-botchedvault-fast",
    "mjh-ncis-fast",
    "mjh-cas39-fast",
    "mjh-aussietreasurehunters-fast",
    "mjh-cas41-fast",
    "mjh-10-christmasmovies",
    "mjh-10-masterchef",
    "mjh-10-historyandwarfare",
    "mjh-10-true-stories",
    "mjh-10-sitcomcentral",
    "mjh-10-grahamnorton",
    "mjh-10-eightoutof10cats",
    "mjh-10-mtvridiculousness",
    "mjh-10-haveyoubeenpayingattention",
    "mjh-10-cheapseats",
    "mjh-10-thankgodyourehere",
    "mjh-10-adultanimation",
    "mjh-10-becker",
    "mjh-10-aussiedramapopup",
    "mjh-10-rookieblue",
    "mjh-10-heartland",
    "mjh-10-prisoner-cell-block-h",
    "mjh-10-diagnosismurder",
    "mjh-10-dallascheerleaders",
    "mjh-10-nexttopmodel",
    "mjh-10-projectrunway",
    "mjh-10-world-of-survivor",
    "mjh-10-mtv-the-shores",
    "mjh-10-embarrassing-bodies",
    "mjh-10-highwaythruhell",
    "mjh-10-cops",
    "mjh-10-medical-emergency",
    "mjh-10-deadlywomen",
    "mjh-10-crime-time",
    "mjh-10-crime-hunters",
    "mjh-10-forty-eight-hours",
    "mjh-10-haunt-tv",
    "mjh-10-jamieoliverchristmas",
    "mjh-10-jamieoliver",
    "mjh-10-anthonybourdain",
    "mjh-10-wildest",
    "mjh-10-shockwave",
    "mjh-10-seasonalmovies",
    "mjh-10-moviesphere",
    "mjh-10-nick-jr",
    "mjh-10-spongebobsquarepants",
    "mjh-10-nicktoons",
    "mjh-10-nicktoons-90s",
    "mjh-10-nickteen",
    "mjh-10-geckotv",
    "mjh-10-youtv",
    "mjh-sbs-sb04",
    "mjh-sbs-france24",
    "mjh-sbs-euronews",
    "mjh-sbs-sb02",
    "mjh-sbs-sb03",
    "mjh-sbs-sysdata_s_p_a_fifa_6",
    "mjh-sbs-sb01",
)}
AU.update(AU_FAST)
SPORTS_GROUP = "05 Sports - 体育"
SPORTS_IDS = {
    "mjh-racing-fast", "mjh-racingwa-fast", "mjh-7afl-fast",
    "mjh-cricketgold-fast", "mjh-livgolfreplays-fast", "mjh-redbull-tv",
    "mjh-sbs-sysdata_s_p_a_fifa_6", "ShandongTVSportsChannel.cn",
}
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
CN.update({
    'BaichengTV.cn': ('jlntv.cn',),
    'ChifengComprehensiveNewsChanel.cn': ('nmtv.cn',),
    'ChinaWeatherChannel.cn': ('weathertv.cn',),
    'ChuxiongNewsChannel.cn': ('yntv.net',),
    'ChuzhouNewsChannel.cn': ('cztv.cc',),
    'ChuzhouPublicChannel.cn': ('cztv.cc',),
    'ChuzhouScienceEducationChannel.cn': ('cztv.cc',),
    'GuangdongSatelliteTV.cn': ('wcetv.com',),
    'HarbinComprehensiveNewsChannel.cn': ('bingchengxinwen.cn',),
    'HarbinMovieChannel.cn': ('bingchengxinwen.cn',),
    'HebiNewsChannel.cn': ('hebitv.com',),
    'LanzhouComprehensiveNewsChannel.cn': ('lzr.com.cn',),
    'LanzhouCultureTourismChannel.cn': ('lzr.com.cn',),
    'PingxiangTVNewsChannel.cn': ('pxitv.com',),
    'QTV2.cn': ('qtv.com.cn',),
    'QTV5.cn': ('qtv.com.cn',),
    'ShandongTVAgriculturalScienceChannel.cn': ('iqilu.com',),
    'ShandongTVChildrensChannel.cn': ('iqilu.com',),
    'ShandongTVLifeChannel.cn': ('iqilu.com',),
    'ShandongTVQiluChannel.cn': ('iqilu.com',),
    'ShandongTVSportsChannel.cn': ('iqilu.com',),
    'ShandongTVVarietyChannel.cn': ('iqilu.com',),
    'SichuanTVWomenandChildrenChannel.cn': ('sctv.com',),
    'SipingTV.cn': ('jlntv.cn',),
    'TonghuaTV.cn': ('jilintv.cn',),
    'XianBusinessInformationChannel.cn': ('xiancity.cn',),
    'XianSilkRoadChannel.cn': ('xiancity.cn',),
    'XizangTVChinese.cn': ('zzxwcm.cn',),
    'YanbianCineseComprehensiveChannel.cn': ('iybtv.cn',),
})
HK = {f"RTHKTV{i}.hk": (f"rthktv{i}-live.akamaized.net",) for i in range(31,37)}
HK.update({"HOYTV.hk": ("hoytv-live-stream.hoy.tv",), "HOYInfotainment.hk": ("hoytv-live-stream.hoy.tv",),
           "HongKongInternationalBusinessChannel.hk": ("hoytv-live-stream.hoy.tv",)})
# Free Samsung Australia channel; not necessarily Chinese-language.
HK["PetClubTV.hk"] = ("petclub-samsungaus.amagi.tv",)
TW = {
    "DaAi1.tw": ("pulltv1.wanfudaluye.com",), "DaAi2.tw": ("pulltv2.wanfudaluye.com",),
    "GoodTV.tw": ("live.streamingfast.net",), "Good2.tw": ("live.streamingfast.net",),
    "TaiwanIndigenousTV.tw": ("streamipcfapp.akamaized.net",),
    "IndigenousTV.tw": ("streamipcf.akamaized.net",),
    "DaliTV.tw": ("dalitv.com.tw",),
}
TW.update({
    "CGNTVChinese.tw": ("d3e05csss9c272.cloudfront.net",),
    "HakkaTV.tw": ("h5cul1yar48um3t.wcetv.com",),
    "TTVNews.tw": ("live.wcetv.com",),
    "WXTV.tw": ("mobile.ccdntech.com",),
})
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
        group = "01b Australia - FAST" if region == "au" and cid in AU_FAST else SOURCES[region][0]
        if cid in SPORTS_IDS:
            group = SPORTS_GROUP
        yield {"region": region, "group": group, "id": cid, "name": name, "url": url,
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
            selected.sort(key=lambda ch: region == "au" and ch["id"] in AU_FAST)
            channels.extend(selected)
            report["sources"][region] = {"url": url, "http": code, "upstream_entries": count, "selected": len(selected)}
        except Exception as e:
            failed = True
            report["sources"][region] = {"url": url, "error": str(e)}
    if failed:
        atomic_write(out / "check-report.json", json.dumps(report, ensure_ascii=False, indent=2)+"\n")
        print("Source failure; prior M3U preserved.", file=sys.stderr)
        return 1
    # Keep sports together at the end regardless of source region.
    channels.sort(key=lambda ch: ch["group"] == SPORTS_GROUP)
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
