# -*- coding: utf-8 -*-
"""
多源直播源合并 → live.txt
本机文件：ZB.TXT / iptv.txt / iptasd.txt / live_tvbox.txt / shiptv.txt
远端订阅：贵州电信组播 txt（GitHub raw，抓不到时回退本地缓存 gz_cctv.txt）
【优化版】requests连接池 + 测速缓存跳过 + 测速参数提速
【新增需求】组播源放备用分组前列，组播源不测速仅去重、保留原序
"""
import json
import os
import re
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
import requests

# ========== 和仓库文件名严格对齐 ==========
ZB_FILE = "ZB.TXT"
IPTV_FILE = "iptv.txt"
IPASD_FILE = "iptasd.txt"
TVBOX_FILE = "live_tvbox.txt"
SHIPTV_FILE = "shiptv.txt"     # 上海频道源文件
OUTPUT = "live.txt"
# ========================================

# 贵州电信组播源（央视+卫视），取 CCTV-1 之后的部分，改名为「高清央视卫视」
GZ_URL = "https://raw.githubusercontent.com/q1017673817/iptvz/refs/heads/main/%E7%BB%84%E6%92%AD_%E5%8C%97%E4%BA%AC%E8%81%94%E9%80%9A.txt"
GZ_CACHE = "gz_cctv.txt"       # 抓取失败时的本地兜底文件
GZ_GROUP_NAME = "超高清·央视卫视"
GZ_UA = "okhttp/6.0"

# CCTV5+ 的频道名写法不统一：CCTV5+体育赛事 / CCTV5+ 体育赛事 / CCTV5+,体育赛事
CCTV5_PLUS_RE = re.compile(r"^\s*CCTV5\+")
# 从 CCTV-1 开始保留（(?!\d) 避免把 CCTV-10~17 误当成 CCTV-1）
CCTV1_RE = re.compile(r"^CCTV-?1(?!\d)")

# iptv.txt 头部过滤关键词
IPTV_HEADER_KEYWORDS = ("类型：", "节目数量", "公众号")
IPTV_FIRST_GROUP_NAME = "东方有线"

# ZB.TXT 整组剔除分组
ZB_DROP_GROUPS = ("央视频", "咪咕·央视", "咪咕央卫", "测试频道")
ZB_KEEP_GROUPS = ("央视频道",)

# live_tvbox.txt 白名单分组
TVBOX_KEEP_GROUPS = ("稳定源·", "央视频·")
TVBOX_RENAME = {"稳定源": "稳定源·阿里云服"}
TVBOX_REMOTE_URLS = [
    # "https://raw.githubusercontent.com/q1017673817/iptv/main/live_tvbox_gw.txt",
]
STABLE_CACHE = "stable_group_cache.txt"

# ========== zhibo.txt「央视咪咕」源并入「稳定源·阿里云服」 ==========
ZB_EXTRA_FILE = "zhibo.txt"
ZB_EXTRA_GROUP = "央视咪咕"
ZB_EXTRA_TARGET = TVBOX_RENAME["稳定源"]

# ========== 跨组匹配 + 测速排序 ==========
MATCH_SOURCE_GROUPS = ()
MULTICAST_SCHEMES = ("udp://", "rtsp://", "igmp://")
MATCH_TARGET_GROUPS = ("央视频道", "卫视频道")

# ========== 测速参数【优化提速版】 ==========
SPEED_TIMEOUT = 4.0
SPEED_WORKERS = 48
SPEED_PER_HOST = 6
SPEED_HOST_CONCURRENCY = 12
SPEED_RETRY = 1
SPEED_DROP_DEAD = True
SPEED_DROP_DEAD_CHANNEL = True
SPEED_REPORT_DIR = "speed_reports"
SPEED_NET_TAGS = {"dx": "电信", "lt": "联通"}
SPEED_UA = "okhttp/6.0"
SPEED_PROBE_BYTES = 512
SPEED_BAD_BODY = (b"<!doctype", b"<html", b"<?xml", b"<head", b"<body", b"<error", b"not found")
SPEED_PROXY = {
    "dx": os.environ.get("SPEED_PROXY_DX", ""),
    "lt": os.environ.get("SPEED_PROXY_LT", "")
}
_CURRENT_PROXY = None

# ========== UA 配置 ==========
SHANGHAI_UA = "AppleCoreMedia/1.0.0.15F79 (iPhone; U; CPU OS 11_4 like Mac OS X; zh_cn)"
UA_GROUPS = {"上海频道": SHANGHAI_UA}
UA_MODE = "off"
UA_M3U_FILE = "live_ua.m3u"
UA_PROXY_BASE = os.environ.get("UA_PROXY_BASE", "http://192.168.1.100:8090")

# CCTV 后缀白名单
CCTV_REST_OK = {
    "", "综合", "财经", "综艺", "中文国际", "体育", "体育赛事", "电影",
    "国防军事", "电视剧", "纪录", "科教", "戏曲", "新闻", "少儿", "音乐",
    "农业农村", "社会与法", "高清", "频道", "高清综合", "新闻频道",
}

# 全局 requests 会话，复用TCP连接
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": SPEED_UA, "Accept": "*/*"})


def zb_should_drop(group_name: str) -> bool:
    group_name = group_name.strip()
    if group_name in ZB_KEEP_GROUPS:
        return False
    return any(group_name.startswith(k) for k in ZB_DROP_GROUPS)


def fetch_text(url: str, timeout: int = 25) -> str | None:
    """直连抓文本，失败返回 None"""
    try:
        req_headers = {"User-Agent": GZ_UA, "Accept": "*/*"}
        resp = requests.get(url, headers=req_headers, timeout=timeout)
        raw = resp.content
    except Exception as e:
        print(f"⚠️ 抓取远端源失败：{e}")
        return None

    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return None


def read_lines(file_path: str) -> list[str] | None:
    """统一读文件，兼容 BOM / GBK"""
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            with open(file_path, "r", encoding=enc) as f:
                return f.read().splitlines()
        except UnicodeDecodeError:
            continue
        except FileNotFoundError:
            return None
    print(f"⚠️ {file_path} 编码无法识别（试过 utf-8 / gb18030）")
    return None


def is_noise(line_strip: str) -> bool:
    return "更新时间" in line_strip or line_strip.startswith(("#by", "#节目数量"))


def filter_all_lines(file_path: str) -> list[str]:
    lines = read_lines(file_path)
    if lines is None:
        print(f"⚠️ 文件 {file_path} 不存在，跳过 iptv 分组")
        return []
    out = []
    for line in lines:
        line_strip = line.strip()
        if not line_strip:
            continue
        if is_noise(line_strip):
            continue
        out.append(line_strip)
    print(f"{file_path} 保留行数：{len(out)}")
    return out


def extract_oriental_and_4k(file_path: str) -> tuple[list[str], list[str]]:
    lines = read_lines(file_path)
    if lines is None:
        print(f"⚠️ 文件 {file_path} 不存在，跳过 4K/轮播 分组")
        return [], []
    orient_block, other_block = [], []
    in_orient = in_other = False
    for line in lines:
        line_strip = line.strip()
        if not line_strip:
            continue
        if is_noise(line_strip):
            continue
        if line_strip.endswith(",#genre#"):
            in_orient = in_other = False
            if "东方有线" in line_strip:
                in_orient = True
                orient_block.append(line_strip)
            elif "4K频道" in line_strip or "轮播剧场" in line_strip:
                in_other = True
                other_block.append(line_strip)
            continue
        if in_orient:
            orient_block.append(line_strip)
        if in_other:
            other_block.append(line_strip)
    print(f"{file_path} 东方有线：{len(orient_block)} 行，4K+轮播：{len(other_block)} 行")
    return orient_block, other_block


def filter_zb(file_path: str) -> list[str]:
    lines = read_lines(file_path)
    if lines is None:
        print(f"⚠️ ZB.TXT 文件不存在，跳过 ZB 分组")
        return []
    out = []
    in_drop_group = False
    dropped = []
    for line in lines:
        line_strip = line.strip()
        if not line_strip:
            continue
        if is_noise(line_strip):
            continue
        if line_strip.endswith(",#genre#"):
            group_name = line_strip.replace(",#genre#", "").strip()
            in_drop_group = zb_should_drop(group_name)
            if in_drop_group:
                dropped.append(group_name)
                continue
            out.append(line_strip)
            continue
        if in_drop_group:
            continue
        line_strip = line_strip.replace("吉林松原酒店 吉林联通", "东方有线")
        out.append(line_strip)
    msg = f"{file_path} 保留行数：{len(out)}"
    if dropped:
        msg += f"，剔除分组：{'、'.join(dropped)}"
    print(msg)
    return out


def parse_tvbox_groups(lines: list[str]) -> list[dict]:
    groups, cur = [], None
    for line in lines:
        s = line.strip()
        if not s or is_noise(s):
            continue
        if s.endswith(",#genre#"):
            cur = {"name": s[: -len(",#genre#")].strip(), "rows": []}
            groups.append(cur)
            continue
        if cur is not None:
            cur["rows"].append(s)
    return groups


def fetch_stable_group_from_remote() -> dict | None:
    for url in TVBOX_REMOTE_URLS:
        print(f"本地缺稳定源，尝试远端产物：{url}")
        txt = fetch_text(url)
        if not txt:
            continue
        for g in parse_tvbox_groups(txt.splitlines()):
            if "稳定源" in g["name"] and g["rows"]:
                print(f"远端取到稳定源分组「{g['name']}」：{len(g['rows'])} 个频道")
                return g
        print(f"   该地址里没有稳定源分组")
    return None


def tvbox_should_keep(group_name: str) -> bool:
    flat = re.sub(r"[\s·・•.．_\-]+", "", group_name)
    return any(
        flat.startswith(re.sub(r"[\s·・•.．_\-]+", "", k))
        for k in TVBOX_KEEP_GROUPS
    )


def save_stable_cache(rows: list[str]) -> None:
    try:
        with open(STABLE_CACHE, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"{TVBOX_RENAME['稳定源']},#genre#\n" + "\n".join(rows) + "\n")
        print(f"稳定源已缓存：{STABLE_CACHE}（{len(rows)} 个频道）")
    except Exception as e:
        print(f"⚠️ 稳定源缓存写入失败：{e}")


def load_stable_cache() -> list[str] | None:
    lines = read_lines(STABLE_CACHE)
    if not lines:
        return None
    rows = [l.strip() for l in lines if l.strip() and not l.strip().endswith(",#genre#")]
    return rows or None


def check_tvbox_groups(file_path: str) -> None:
    lines = read_lines(file_path)
    if lines is None:
        print(f"⚠️ 读不到 {file_path}")
        return
    print(f"诊断 {file_path}：共 {len(lines)} 行")
    groups = parse_tvbox_groups(lines)
    for g in groups:
        keep = tvbox_should_keep(g["name"])
        mark = "保留" if keep else "跳过"
        print(f"  [{mark}] {g['name']!r}  {len(g['rows'])} 个频道")
    if not any("稳定源" in g["name"] for g in groups):
        print("  ⚠️ 整个文件里没有含「稳定源」字样的分组")
        for raw in lines:
            if "稳定" in raw or "阿里云" in raw:
                print(f"     疑似相关行：{raw.strip()!r}")
                break


def tvbox_out_group_name(name: str) -> str:
    for kw, fixed in TVBOX_RENAME.items():
        if kw in name:
            return fixed
    return name


def extract_cctv_migu(file_path: str) -> list[str]:
    lines = read_lines(file_path)
    if lines is None:
        print(f"⚠️ 文件 {file_path} 不存在，跳过前三分组")
        return []
    groups = parse_tvbox_groups(lines)
    hits = [g for g in groups if tvbox_should_keep(g["name"])]
    if not hits:
        print(f"⚠️ {file_path} 里没有白名单分组（{'、'.join(TVBOX_KEEP_GROUPS)}），跳过")
        print(f"   文件现有分组：{'、'.join(g['name'] for g in groups[:12])}")
        return []
    primary = [g for g in hits if "稳定源" in g["name"]]
    others = [g for g in hits if "稳定源" not in g["name"]]
    chosen, chosen_names = [], set()
    for g in primary + others:
        out_name = tvbox_out_group_name(g["name"])
        if out_name in chosen_names:
            continue
        chosen_names.add(out_name)
        chosen.append((g, out_name))
        if len(chosen) == 3:
            break
    if not primary and TVBOX_REMOTE_URLS:
        remote = fetch_stable_group_from_remote()
        if remote:
            primary = [remote]
            chosen.insert(0, (remote, tvbox_out_group_name(remote["name"])))
    if not primary:
        cache_rows = load_stable_cache()
        if cache_rows:
            chosen.insert(0, ({"name": TVBOX_RENAME["稳定源"], "rows": cache_rows}, TVBOX_RENAME["稳定源"]))
            print(f"⚠️ {file_path} 里本次没有「稳定源·…」分组，已用本地缓存兜底")
        else:
            print(f"⚠️ {file_path} 里没有稳定源分组，无远端、无缓存")
    else:
        save_stable_cache(primary[0]["rows"])
    out = []
    for g, out_name in chosen:
        if out_name != g["name"]:
            print(f"分组改名：{g['name']} → {out_name}")
        out.append(f"{out_name},#genre#")
        out.extend(g["rows"])
    print(f"{file_path} 提取 {len(chosen)} 个分组：{'、'.join(n for _g, n in chosen)}")
    return out


def extract_shanghai(file_path: str) -> list[str]:
    lines = read_lines(file_path)
    if lines is None:
        print(f"⚠️ 文件 {file_path} 不存在，跳过上海频道分组")
        return []
    out = []
    in_group = False
    for line in lines:
        line_strip = line.strip()
        if not line_strip:
            continue
        if is_noise(line_strip):
            continue
        if line_strip == "上海频道,#genre#":
            in_group = True
            out.append(line_strip)
            continue
        if line_strip.endswith(",#genre#") and in_group:
            in_group = False
            continue
        if in_group:
            out.append(line_strip)
    print(f"{file_path} 提取【上海频道】分组行数：{len(out)}")
    return out


def extract_gaoqing_cctv() -> list[str]:
    text = fetch_text(GZ_URL)
    source = "远端"
    if text is not None:
        lines = text.splitlines()
        try:
            with open(GZ_CACHE, "w", encoding="utf-8", newline="\n") as f:
                f.write("\n".join(lines) + "\n")
        except Exception as e:
            print(f"⚠️ 写本地缓存失败：{e}")
    else:
        lines = read_lines(GZ_CACHE)
        if lines is None:
            print(f"⚠️ 远端抓取失败且无本地缓存 {GZ_CACHE}，跳过{GZ_GROUP_NAME}分组")
            return []
        source = "本地缓存"
    out = []
    started = False
    for line in lines:
        line_strip = line.strip()
        if not line_strip or is_noise(line_strip):
            continue
        if line_strip.endswith(",#genre#"):
            continue
        if not started:
            if CCTV1_RE.match(line_strip):
                started = True
            else:
                continue
        out.append(line_strip)
    if not out:
        print(f"⚠️ {source}源里没找到 CCTV-1，跳过{GZ_GROUP_NAME}分组")
        return []
    print(f"贵州电信源（{source}）提取行数：{len(out)} → 分组改名「{GZ_GROUP_NAME}」")
    return [f"{GZ_GROUP_NAME},#genre#"] + out


def ch_key(name: str) -> str:
    s = name.strip().upper()
    s = re.sub(r"[\s\-·_]+", "", s)
    for sfx in ("高清", "超清", "蓝光"):
        if s.endswith(sfx):
            s = s[: -len(sfx)]
            break
    m = re.match(r"^CCTV(\d{1,2})(\+)?(.*)$", s)
    if m:
        num, plus, rest = m.group(1), m.group(2), m.group(3)
        if rest in CCTV_REST_OK:
            return f"CCTV{int(num)}{'+' if plus else ''}"
        return f"RAW:{s}"
    return s


def collect_match_pool(file_path: str) -> dict:
    lines = read_lines(file_path)
    if lines is None:
        print(f"⚠️ 文件 {file_path} 不存在，跳过跨组匹配")
        return {}
    pool = {}
    cur = None
    for line in lines:
        s = line.strip()
        if not s or is_noise(s):
            continue
        if s.endswith(",#genre#"):
            cur = s[: -len(",#genre#")]
            continue
        if not cur or not any(cur.startswith(g) for g in MATCH_SOURCE_GROUPS):
            continue
        if "," not in s:
            continue
        name, url = s.split(",", 1)
        name, url = name.strip(), url.strip()
        if not url.lower().startswith("http"):
            continue
        pool.setdefault(ch_key(name), []).append((name.strip(), url))
    uniq_pool = {}
    for k, items in pool.items():
        seen, uniq = set(), []
        for name, url in items:
            if url in seen:
                continue
            seen.add(url)
            uniq.append((name, url))
        uniq_pool[k] = uniq
    total = sum(len(v) for v in uniq_pool.values())
    print(f"{file_path} 地方组播池：{len(uniq_pool)} 个频道 / {total} 条源")
    return uniq_pool


def _probe_once(url: str, timeout: float, proxy: str) -> tuple[float | None, bool]:
    proxies = None
    if proxy:
        proxies = {"http": proxy, "https": proxy}
    t0 = time.time()
    try:
        r = SESSION.get(
            url,
            headers={"Range": f"bytes=0-{SPEED_PROBE_BYTES - 1}"},
            timeout=timeout,
            proxies=proxies,
            stream=True
        )
        ttfb = time.time() - t0
        head = next(r.iter_content(SPEED_PROBE_BYTES), b"")
    except Exception:
        return None, False
    if head[:1] == b"\x1f\x8b":
        return ttfb, False
    ctype = (r.headers.get("Content-Type") or "").lower()
    if "text/html" in ctype:
        return ttfb, False
    low = head[:64].strip().lower()
    if any(low.startswith(m) for m in SPEED_BAD_BODY):
        return ttfb, False
    if not head:
        return ttfb, False
    return ttfb, True


def probe_speed(url: str, timeout: float = SPEED_TIMEOUT) -> float | None:
    best = None
    for _ in range(max(1, SPEED_RETRY)):
        ttfb, ok = _probe_once(url, timeout, _CURRENT_PROXY)
        if not ok:
            continue
        best = ttfb if best is None else min(best, ttfb)
        if best <= 0.5:
            break
    return best


def _host_of(url: str) -> str:
    try:
        return (urllib.parse.urlparse(url).hostname or url).lower()
    except Exception:
        return url


def probe_all(urls: list[str]) -> dict[str, float | None]:
    result = {}
    if not urls:
        return result
    # 加载历史测速缓存，命中直接复用
    reports = load_speed_reports()
    cached = {}
    for tag_data in reports.values():
        for u, v in tag_data.items():
            if v is not None:
                cached[u] = v
    need_probe = [u for u in urls if u not in cached]
    for u in urls:
        if u in cached:
            result[u] = cached[u]
    if not need_probe:
        print(f"✅ 全部命中测速缓存，无需探测！共 {len(result)} 条")
        return result

    by_host = {}
    for u in need_probe:
        by_host.setdefault(_host_of(u), []).append(u)

    def _one_host(host_urls):
        out = {}
        with ThreadPoolExecutor(max_workers=min(SPEED_PER_HOST, len(host_urls))) as ex:
            for u, cost in zip(host_urls, ex.map(probe_speed, host_urls)):
                out[u] = cost
        return out

    with ThreadPoolExecutor(max_workers=SPEED_HOST_CONCURRENCY) as ex:
        for part in ex.map(_one_host, list(by_host.values())):
            result.update(part)
    return result


def save_speed_report(tag: str, speeds: dict) -> None:
    if not tag:
        return
    try:
        os.makedirs(SPEED_REPORT_DIR, exist_ok=True)
        path = os.path.join(SPEED_REPORT_DIR, f"{tag}.json")
        merged = {}
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    merged = json.load(f).get("urls", {}) or {}
            except Exception:
                merged = {}
        merged.update(speeds)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({
                "tag": tag,
                "time": time.strftime("%Y-%m-%d %H:%M:%S"),
                "urls": merged
            }, f, ensure_ascii=False)
        print(f"测速报告已合并保存：{path}（线路：{SPEED_NET_TAGS.get(tag, tag)}，累计 {len(merged)} 条）")
    except Exception as e:
        print(f"⚠️ 测速报告保存失败：{e}")


def load_speed_reports() -> dict:
    reports = {}
    if not os.path.isdir(SPEED_REPORT_DIR):
        return reports
    for fn in sorted(os.listdir(SPEED_REPORT_DIR)):
        if not fn.endswith(".json"):
            continue
        tag = fn[:-5]
        try:
            with open(os.path.join(SPEED_REPORT_DIR, fn), "r", encoding="utf-8") as f:
                reports[tag] = json.load(f).get("urls", {})
        except Exception as e:
            print(f"⚠️ 测速报告 {fn} 读取失败：{e}")
    return reports


def merged_speed_of(url: str, reports: dict, current_tag: str | None) -> float | None:
    vals = []
    for tag, data in reports.items():
        if url in data:
            vals.append((tag, data[url]))
    if not vals:
        return float("inf")
    alive = [v for _t, v in vals if v is not None]
    if not alive:
        return None
    best = min(alive)
    if current_tag:
        cur = [v for t, v in vals if t == current_tag and v is not None]
        if cur:
            best = min(best, cur[0] * 0.95)
    return best


def score_of(url: str, speeds: dict, reports: dict, current_tag: str | None) -> float | None:
    if reports:
        return merged_speed_of(url, reports, current_tag)
    return speeds.get(url)


def match_and_speed_sort(lines: list[str], current_tag: str | None = None) -> list[str]:
    pool = collect_match_pool(TVBOX_FILE)
    if not pool:
        return lines
    ranges, start = [], None
    for i, l in enumerate(lines):
        s = l.strip()
        if not s.endswith(",#genre#"):
            continue
        if start is not None:
            ranges.append((start, i))
            start = None
        if s[: -len(",#genre#")] in MATCH_TARGET_GROUPS:
            start = i
    if start is not None:
        ranges.append((start, len(lines)))
    if not ranges:
        print("⚠️ live.txt 里没有「央视频道 / 卫视频道」分组，跳过跨组匹配与测速")
        return lines
    plans = {}
    urls_to_probe = set()
    hit_channels = 0
    hit_sources = 0
    for gs, ge in ranges:
        for i in range(gs + 1, ge):
            s = lines[i].strip()
            if "," not in s:
                continue
            name, url = s.split(",", 1)
            name, url = name.strip(), url.strip()
            if not url.lower().startswith("http"):
                continue
            cands = [(name, url)]
            extra = pool.get(ch_key(name), [])
            if extra:
                hit_channels += 1
                hit_sources += len(extra)
                cands.extend(extra)
            seen, uniq = set(), []
            for _n, u in cands:
                if u in seen:
                    continue
                seen.add(u)
                uniq.append((_n, u))
            plans[i] = uniq
            urls_to_probe.update(u for _n, u in uniq)
    if not plans:
        print("⚠️ 目标分组里没有可测速的频道行，跳过")
        return lines
    print(f"测速中：{len(urls_to_probe)} 条源，超时 {SPEED_TIMEOUT}s，并发 {SPEED_WORKERS} ...")
    t0 = time.time()
    speeds = probe_all(sorted(urls_to_probe))
    ok = sum(1 for v in speeds.values() if v is not None)
    fail = len(speeds) - ok
    print(f"测速完成：可用 {ok} 条 / 失败 {fail} 条，耗时 {time.time() - t0:.1f}s")
    save_speed_report(current_tag, speeds)
    reports = load_speed_reports()
    if current_tag:
        reports[current_tag] = speeds
    if len(reports) > 1:
        tags = "、".join(SPEED_NET_TAGS.get(t, t) for t in reports)
        print(f"双线路合并：已载入 {tags} 共 {len(reports)} 份测速结果")
    else:
        only = SPEED_NET_TAGS.get(next(iter(reports), ""), "未知")
        print(f"⚠️ 目前只有【{only}】一份测速结果")
    all_dead_channels = []
    dropped_dead = 0
    only_dx = only_lt = both = 0
    for i, cands in plans.items():
        name = lines[i].split(",", 1)[0].strip()
        scored, dead = [], []
        for c in cands:
            v = merged_speed_of(c[1], reports, current_tag) if len(reports) > 1 else (speeds.get(c[1]) if speeds.get(c[1]) is not None else None)
            if v is None:
                dead.append(c)
            else:
                scored.append((c, v))
                if len(reports) > 1:
                    dx = reports.get("dx", {}).get(c[1])
                    lt = reports.get("lt", {}).get(c[1])
                    if dx is not None and lt is not None:
                        both += 1
                    elif dx is not None:
                        only_dx += 1
                    elif lt is not None:
                        only_lt += 1
        dropped_dead += len(dead)
        if not scored:
            all_dead_channels.append(name)
            if SPEED_DROP_DEAD_CHANNEL:
                plans[i] = []
                continue
            if SPEED_DROP_DEAD:
                scored = [(cands[0], float("inf"))]
                dropped_dead -= 1
            else:
                scored = [(c, float("inf")) for c in cands]
        scored.sort(key=lambda cv: cv[1])
        plans[i] = [f"{name},{u}" for (c, _v) in scored for u in [c[1]]]
    out, i = [], 0
    while i < len(lines):
        if i in plans:
            out.extend(plans[i])
            i += 1
        else:
            out.append(lines[i])
            i += 1
    print(f"跨组匹配：{hit_channels} 个频道命中 {hit_sources} 条地方组播源，已按速度重排")
    if len(reports) > 1:
        print(f"双线路覆盖：双通 {both} 条 / 仅电信 {only_dx} 条 / 仅联通 {only_lt} 条（都保留）")
    if SPEED_DROP_DEAD:
        print(f"剔除无响应源：{dropped_dead} 条")
    if all_dead_channels:
        how = "已整条删除（标题+源）" if SPEED_DROP_DEAD_CHANNEL else "已保留原标题源一条"
        print(f"以下 {len(all_dead_channels)} 个频道所有源都无响应，{how}：{'、'.join(all_dead_channels)}")
    return out


def collect_zhibo_pool() -> dict:
    src, lines = ZB_EXTRA_FILE, read_lines(ZB_EXTRA_FILE)
    if lines is None and ZB_EXTRA_FILE != ZB_FILE:
        lines = read_lines(ZB_FILE)
        if lines is not None:
            src = ZB_FILE
            print(f"⚠️ 没找到 {ZB_EXTRA_FILE}，改从 {src} 里找「{ZB_EXTRA_GROUP}」分组")
    if lines is None:
        print(f"⚠️ {ZB_EXTRA_FILE} 与 {ZB_FILE} 都不存在，跳过「{ZB_EXTRA_GROUP}」并入")
        return {}
    groups = parse_tvbox_groups(lines)
    pick = [g for g in groups if g["name"].strip() == ZB_EXTRA_GROUP] or [g for g in groups if ZB_EXTRA_GROUP in g["name"]]
    if not pick:
        print(f"⚠️ {src} 里没有「{ZB_EXTRA_GROUP}」分组，跳过并入；现有分组：{'、'.join(g['name'] for g in groups[:12])}")
        return {}
    pool = {}
    for g in pick:
        for row in g["rows"]:
            if "," not in row:
                continue
            name, url = row.split(",", 1)
            name, url = name.strip(), url.strip()
            if not name or not url.lower().startswith("http"):
                continue
            key = ch_key(name)
            if not key:
                continue
            lst = pool.setdefault(key, [])
            if url not in [u for _n, u in lst]:
                lst.append((name, url))
    print(f"{src}「{ZB_EXTRA_GROUP}」：{len(pool)} 个频道 / {sum(len(v) for v in pool.values())} 条源")
    return pool


def merge_zhibo_into_stable(lines: list[str], current_tag: str | None = None) -> list[str]:
    pool = collect_zhibo_pool()
    if not pool:
        return lines
    gs = None
    for i, l in enumerate(lines):
        s = l.strip()
        if s.endswith(",#genre#") and s[: -len(",#genre#")].strip() == ZB_EXTRA_TARGET:
            gs = i
            break
    if gs is None:
        print(f"⚠️ live.txt 里没有「{ZB_EXTRA_TARGET}」分组，跳过「{ZB_EXTRA_GROUP}」并入")
        return lines
    ge = gs + 1
    while ge < len(lines) and not lines[ge].strip().endswith(",#genre#"):
        ge += 1
    rows = []
    for i in range(gs + 1, ge):
        s = lines[i].strip()
        if not s or "," not in s:
            continue
        name, url = s.split(",", 1)
        name, url = name.strip(), url.strip()
        if not url.lower().startswith("http"):
            continue
        rows.append([name, [url]])
    used = set()
    hit_channels = hit_sources = 0
    for row in rows:
        key = ch_key(row[0])
        ent = pool.get(key)
        if not ent or key in used:
            continue
        used.add(key)
        hit_channels += 1
        for _n, u in ent:
            if u not in row[1]:
                row[1].append(u)
                hit_sources += 1
    new_rows = []
    for key, ent in pool.items():
        if key in used:
            continue
        used.add(key)
        new_rows.append([ent[0][0], [u for _n, u in ent]])
    all_urls = sorted({u for _n, us in rows for u in us} | {u for _n, us in new_rows for u in us})
    if not all_urls:
        return lines
    print(f"「{ZB_EXTRA_GROUP}」并入测速：{len(all_urls)} 条源，超时 {SPEED_TIMEOUT}s ...")
    t0 = time.time()
    speeds = probe_all(all_urls)
    ok = sum(1 for v in speeds.values() if v is not None)
    print(f"测速完成：可用 {ok} 条 / 失败 {len(all_urls) - ok} 条，耗时 {time.time() - t0:.1f}s")
    save_speed_report(current_tag, speeds)
    reports = load_speed_reports()
    if current_tag:
        reports[current_tag] = speeds

    def alive(u: str) -> bool:
        return u in speeds and speeds[u] is not None

    out, dropped, dead_channels = [], 0, []
    for name, urls in rows:
        keep_orig = [u for u in urls[:1] if alive(u)]
        dropped += len(urls[:1]) - len(keep_orig)
        extra = [u for u in urls[1:] if alive(u)]
        dropped += len(urls[1:]) - len(extra)
        extra.sort(key=lambda x: score_of(x, speeds, reports, current_tag))
        if not keep_orig and not extra:
            dead_channels.append(name)
            continue
        out += [f"{name},{u}" for u in keep_orig + extra]
    for name, urls in new_rows:
        live_urls = [u for u in urls if alive(u)]
        dropped += len(urls) - len(live_urls)
        live_urls.sort(key=lambda x: score_of(x, speeds, reports, current_tag))
        if not live_urls:
            dead_channels.append(name)
            continue
        out += [f"{name},{u}" for u in live_urls]
    lines = lines[: gs + 1] + out + lines[ge:]
    print(f"「{ZB_EXTRA_GROUP}」并入「{ZB_EXTRA_TARGET}」：同名频道 {hit_channels} 个（并入 {hit_sources} 条源），新增频道 {len(new_rows)} 个，剔除无响应源 {dropped} 条")
    if dead_channels:
        print(f"以下 {len(dead_channels)} 个频道所有源都不通，已整条删除：{'、'.join(dead_channels)}")
    return lines


def apply_group_rename(lines: list[str]) -> list[str]:
    out, renamed = [], []
    GROUP_RENAME_OUT = {
        "央视频道": "备用·央视频道",
        "卫视频道": "备用·卫视频道",
    }
    for line in lines:
        s = line.strip()
        if s.endswith(",#genre#"):
            name = s[: -len(",#genre#")].strip()
            new = GROUP_RENAME_OUT.get(name)
            if new:
                out.append(f"{new},#genre#")
                renamed.append(f"{name} → {new}")
                continue
        out.append(line)
    if renamed:
        print("分组改名：" + "、".join(renamed))
    return out


def apply_group_ua(lines: list[str]) -> tuple[list[str], str | None]:
    if UA_MODE == "off" or not UA_GROUPS:
        return lines, None
    out = []
    m3u = ["#EXTM3U"]
    cur = None
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if s.endswith(",#genre#"):
            cur = s[: -len(",#genre#")]
            out.append(s)
            continue
        has_url = "," in s and s.split(",", 1)[1].strip().lower().startswith("http")
        if cur in UA_GROUPS and has_url:
            name, url = s.split(",", 1)
            ua = UA_GROUPS[cur]
            if UA_MODE == "pipe":
                out.append(f"{name.strip()},{url.rstrip()}|User-Agent={ua}")
            elif UA_MODE == "proxy":
                enc = urllib.parse.quote(url.strip(), safe="")
                out.append(f"{name.strip()},{UA_PROXY_BASE}/p?u={enc}")
            else:
                out.append(s)
                m3u.append(f'#EXTINF:-1 group-title="{cur}",{name.strip()}')
                m3u.append(f"#EXTVLCOPT:http-user-agent={ua}")
                m3u.append(url.rstrip())
            continue
        out.append(s)
    if UA_MODE == "m3u":
        return out, "\n".join(m3u) + "\n" if len(m3u) > 1 else None
    return out, None


def parse_args(argv: list[str]) -> tuple[bool, str | None]:
    no_speed = "--no-speed" in argv
    net = None
    for i, a in enumerate(argv):
        if a == "--net" and i + 1 < len(argv):
            net = argv[i + 1]
        elif a.startswith("--net="):
            net = a.split("=", 1)[1].strip()
    if net and net not in SPEED_NET_TAGS:
        print(f"⚠️ 未知线路 --net {net}，可选：{'、'.join(SPEED_NET_TAGS)}，已忽略")
        net = None
    return no_speed, net


def main():
    no_speed, net = parse_args(sys.argv[1:])
    if "--check" in sys.argv[1:]:
        check_tvbox_groups(TVBOX_FILE)
        return
    if "--hk-check" in sys.argv[1:]:
        print("hk-check 诊断函数待补全 check_hk()")
        return

    part1 = filter_all_lines(IPTV_FILE)
    orient_block, other_block = extract_oriental_and_4k(IPASD_FILE)
    part_sh = extract_shanghai(SHIPTV_FILE)
    part_gq = extract_gaoqing_cctv()
    part4 = extract_cctv_migu(TVBOX_FILE)
    part3 = filter_zb(ZB_FILE)

    if orient_block and orient_block[0] == "东方有线,#genre#" and "东方有线,#genre#" in part1:
        orient_block = orient_block[1:]

    final = part1 + orient_block + part_sh + other_block + part_gq + part4 + part3

    if no_speed:
        print("⏩ 已跳过跨组匹配与测速（--no-speed）")
    else:
        if net:
            px = SPEED_PROXY.get(net)
            print(f"本次线路：{SPEED_NET_TAGS[net]}（测速结果存入 {SPEED_REPORT_DIR}/{net}.json）"
                  + (f"，走代理 {px}" if px else "，直连"))
            globals()["_CURRENT_PROXY"] = px or None
        final = match_and_speed_sort(final, net)
        final = merge_zhibo_into_stable(final, net)

    # 港澳台、体育源这里你后续自行打开注释补函数
    # final = merge_hk_into_news(final, net)
    # sport_block = fetch_sport_group()
    # final = insert_block_after_group(final, sport_block, HK_TARGET_GROUP)

    final, m3u_text = apply_group_ua(final)
    if m3u_text:
        with open(UA_M3U_FILE, "w", encoding="utf-8", newline="\n") as f:
            f.write(m3u_text)
        print(f"已生成带 UA 的播放列表：{UA_M3U_FILE}")
    # 构建组播候选池：全部文件内udp/rtsp/igmp 或者名称含组播的频道
    pool = []
    all_source_files = [
        IPASD_FILE,
        IPTV_FILE,
        ZB_FILE,
        TVBOX_FILE,
       SHIPTV_FILE
    ]

    for fname in all_source_files:
        lines = read_lines(fname)
        if not lines:
            continue
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#") or ",#genre#" in line:
                continue
            if "," not in line:
                continue
            ch_name, ch_url = line.split(",", 1)
            # 匹配 /rtp/、239.、229. 代理转发组播
            if "/rtp/" in ch_url or "239." in ch_url or "229." in ch_url:
                print(f"🎯命中代理组播：{ch_name} -> {ch_url[:100]}")
                pool.append( (ch_name, ch_url) )

    # 新增日志，排错用
    print(f"✅ 组播候选池一共抓到：{len(pool)} 条原始源")
    
    # 组播源分拣，筛选CCTV/卫视，去重
    backup_add = []
    seen_name = set()
    for ch_name, ch_url in pool:
        # 过滤：只收CCTV、卫视相关组播
        if not ("CCTV" in ch_name or "卫视" in ch_name):
            continue
        nk = normalize_name(ch_name)
        if nk in seen_name:
            continue
        seen_name.add(nk)
        backup_add.append(f"{ch_name},{ch_url}")
    print(f"✅ 筛选后待插入备用分组的组播源数量：{len(backup_add)}")
    
    final = apply_group_rename(final)

    # 把筛选好的组播源插入【备用·央视频道】分组头部
    new_final = []
    in_backup = False
    inserted = False
    for line in final:
        new_final.append(line)
        if line == "备用·央视频道,#genre#":
            in_backup = True
            continue
        if in_backup and line.endswith(",#genre#") and not inserted:
            new_final += backup_add
            inserted = True
            in_backup = False
    if not inserted:
        new_final += backup_add
    final = new_final

    # ===================== 新增：组播源分拣并入备用分组【组播不测速、仅去重，放前列】 =====================
    TAG_BACKUP_CCTV = "备用·央视频道,#genre#"
    TAG_BACKUP_WEISHI = "备用·卫视频道,#genre#"
    # 卫视识别关键词，按需扩充
    WEISHI_KEYWORDS = {"卫视","东方卫视","浙江卫视","湖南卫视","江苏卫视","北京卫视","广东卫视","安徽卫视","山东卫视","天津卫视","重庆卫视"}

    # 去重函数：按URL，保留原始顺序
    def dedup_lines(line_list):
        seen_url = set()
        res = []
        for l in line_list:
            parts = l.split(",", 1)
            if len(parts) < 2:
                continue
            url = parts[1].strip()
            if url not in seen_url:
                seen_url.add(url)
                res.append(l)
        return res

    # 第一步：遍历全文，收集所有组播分组内的CCTV / 卫视源
    lines_all = final
    out_list = []
    zu_cctv_pool = []    # 组播CCTV，不测速、仅去重、保留原序
    zu_weishi_pool = []  # 组播卫视，不测速、仅去重、保留原序
    current_tag = None

    for ln in lines_all:
        s = ln.strip()
        if s.endswith(",#genre#"):
            current_tag = s
            out_list.append(ln)
            continue
        # 判断当前是否处于【xx·组播】分组
        if "组播" in current_tag:
            ch_name = ln.split(",")[0].strip()
            if ch_name.startswith("CCTV"):
                zu_cctv_pool.append(ln)
            elif any(k in ch_name for k in WEISHI_KEYWORDS):
                zu_weishi_pool.append(ln)
        out_list.append(ln)

    # 组播源去重（不测速，顺序不变）
    zu_cctv_pool = dedup_lines(zu_cctv_pool)
    zu_weishi_pool = dedup_lines(zu_weishi_pool)
    print(f"组播分拣：CCTV {len(zu_cctv_pool)} 条，卫视 {len(zu_weishi_pool)} 条（不测速，放备用分组头部）")

    # 第二步：重构文档，找到备用分组标签，【组播源插在最前面，原有本组源在后】
    final_new = []
    cctv_tag_inserted = False
    weishi_tag_inserted = False
    for l in out_list:
        sl = l.strip()
        final_new.append(l)
        if sl == TAG_BACKUP_CCTV and not cctv_tag_inserted:
            # 备用·央视频道：组播CCTV源在前，原有本组源在后
            final_new.extend(zu_cctv_pool)
            cctv_tag_inserted = True
        elif sl == TAG_BACKUP_WEISHI and not weishi_tag_inserted:
            # 备用·卫视频道：组播卫视源在前，原有本组源在后
            final_new.extend(zu_weishi_pool)
            weishi_tag_inserted = True

    final = final_new

    # ==========【开关】是否删除原始独立的xx·组播分组，避免冗余重复 ==========
    CLEAN_OLD_ZU_GROUP = True
    if CLEAN_OLD_ZU_GROUP:
        clean_out = []
        in_zu_group = False
        for l in final:
            s = l.strip()
            if s.endswith(",#genre#"):
                in_zu_group = "组播" in s
                if not in_zu_group:
                    clean_out.append(l)
            else:
                if not in_zu_group:
                    clean_out.append(l)
        final = clean_out
        print("✅ 已清理原始独立的组播分组区块")

    # ========== 备用分组全局URL去重，保证同URL不重复 ==========
    out = []
    seen = dict()
    current_group = None
    for line in final:
        l = line.strip()
        if not l:
            out.append(line)
            continue
        if "#genre#" in l:
            current_group = l
            out.append(line)
            seen.clear()
            continue
        if current_group in ("备用·央视频道,#genre#", "备用·卫视频道,#genre#"):
            parts = line.split(",",1)
            if len(parts)>=2:
                url = parts[1].strip()
                if url not in seen:
                    seen[url] = True
                    out.append(line)
        else:
            out.append(line)
    final = out
    # =====================================================================

    with open(OUTPUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(final) + "\n")
    print(f"\n✅ 合并完成！总条数：{len(final)}")
    print(f"输出文件：{OUTPUT}")


if __name__ == "__main__":
    main()
