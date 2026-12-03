# -*- coding: utf-8 -*-
"""
多源直播源合并 → live.txt
本机文件：ZB.TXT / iptv.txt / iptasd.txt / live_tvbox.txt / shiptv.txt
远端订阅：贵州电信组播 txt（GitHub raw，抓不到时回退本地缓存 gz_cctv.txt）
精简版：移除全部测速，稳定源无则跳过
新增：稳定源·阿里云服 组内 CCTV 固定顺序排序
新增：备用·央视频道、备用·卫视频道 组内去重 + 并发测速剔除无效源
"""
import os
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

# ========== 和仓库文件名严格对齐 ==========
ZB_FILE = "ZB.TXT"
IPTV_FILE = "iptv.txt"
IPASD_FILE = "iptasd.txt"
TVBOX_FILE = "live_tvbox.txt"
SHIPTV_FILE = "shiptv.txt"
OUTPUT = "live.txt"
# ========================================

GZ_URL = "https://raw.githubusercontent.com/q1017673817/iptvz/refs/heads/main/%E7%BB%84%E6%92%AD_%E5%8C%97%E4%BA%AC%E8%81%94%E9%80%9A.txt"
GZ_CACHE = "gz_cctv.txt"
GZ_GROUP_NAME = "超高清·央视卫视"
GZ_UA = "okhttp/6.0"

CCTV5_PLUS_RE = re.compile(r"^\s*CCTV5\+")
CCTV1_RE = re.compile(r"^CCTV-?1(?!\d)")

IPTV_HEADER_KEYWORDS = ("类型：", "节目数量", "公众号")
IPTV_FIRST_GROUP_NAME = "东方有线"

ZB_DROP_GROUPS = ("央视频", "咪咕·央视", "咪咕央卫", "测试频道")
ZB_KEEP_GROUPS = ("央视频道",)

TVBOX_KEEP_GROUPS = ("稳定源·", "央视频·")
TVBOX_RENAME = {"稳定源": "稳定源·阿里云服"}

ZB_EXTRA_FILE = "zhibo.txt"
ZB_EXTRA_GROUP = "央视咪咕"
ZB_EXTRA_TARGET = TVBOX_RENAME["稳定源"]

SHANGHAI_UA = "AppleCoreMedia/1.0.0.15F79 (iPhone; U; CPU OS 11_4 like Mac OS X; zh_cn)"
UA_GROUPS = {"上海频道": SHANGHAI_UA}
UA_MODE = "off"
UA_M3U_FILE = "live_ua.m3u"
UA_PROXY_BASE = os.environ.get("UA_PROXY_BASE", "http://192.168.1.100:8090")

CCTV_REST_OK = {
    "", "综合", "财经", "综艺", "中文国际", "体育", "体育赛事", "电影",
    "国防军事", "电视剧", "纪录", "科教", "戏曲", "新闻", "少儿", "音乐",
    "农业农村", "社会与法", "高清", "频道", "高清综合", "新闻频道",
}

# 稳定源·阿里云服 CCTV 固定顺序
CCTV_FIX_ORDER = [
    "CCTV1", "CCTV2", "CCTV3", "CCTV4", "CCTV5", "CCTV5+",
    "CCTV6", "CCTV7", "CCTV8", "CCTV9", "CCTV10", "CCTV11",
    "CCTV12", "CCTV13", "CCTV14", "CCTV15"
]

# 需要测速+去重的分组
SPEED_TEST_GROUPS = {
    "备用·央视频道,#genre#",
    "备用·卫视频道,#genre#"
}
TEST_TIMEOUT = 3
MAX_WORKERS = 12  # 并发数量，Action 里不要开太大


def check_url_ok(url: str) -> bool:
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": GZ_UA})
        with urllib.request.urlopen(req, timeout=TEST_TIMEOUT):
            return True
    except Exception:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": GZ_UA})
            with urllib.request.urlopen(req, timeout=TEST_TIMEOUT) as r:
                return r.getcode() < 400
        except Exception:
            return False


def batch_check_urls(rows: list[str]) -> list[str]:
    """批量并发测速，保持原有顺序，过滤失效"""
    task_map = {}
    for row in rows:
        if "," not in row:
            task_map[row] = None
            continue
        _, url = row.split(",", 1)
        task_map[row] = url.strip()

    ok_set = set()
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        future_to_row = {
            executor.submit(check_url_ok, url): row
            for row, url in task_map.items()
            if url is not None
        }
        for future in as_completed(future_to_row):
            row = future_to_row[future]
            try:
                if future.result():
                    ok_set.add(row)
            except Exception:
                pass
    # 按原来顺序返回有效的
    return [r for r in rows if task_map[r] is None or r in ok_set]


def process_aliyun_group(group_lines: list[str]) -> list[str]:
    """稳定源·阿里云服,#genre# 组内排序"""
    name_map = {}
    other_list = []
    for line in group_lines:
        line = line.strip()
        if not line or "," not in line:
            continue
        name, url = line.split(",", 1)
        if name in CCTV_FIX_ORDER:
            if name not in name_map:
                name_map[name] = []
            name_map[name].append(url)
        else:
            other_list.append(line)
    result = []
    for c_name in CCTV_FIX_ORDER:
        if c_name in name_map:
            for u in name_map[c_name]:
                result.append(f"{c_name},{u}")
    result.extend(other_list)
    return result


def zb_should_drop(group_name: str) -> bool:
    group_name = group_name.strip()
    if group_name in ZB_KEEP_GROUPS:
        return False
    return any(group_name.startswith(k) for k in ZB_DROP_GROUPS)


def fetch_text(url: str, timeout: int = 25) -> str | None:
    try:
        import urllib.request
        req = urllib.request.Request(url, headers={"User-Agent": GZ_UA, "Accept": "*/*"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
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
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            with open(file_path, "r", encoding=enc) as f:
                return f.read().splitlines()
        except UnicodeDecodeError:
            continue
        except FileNotFoundError:
            return None
    print(f"⚠️ {file_path} 编码无法识别")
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
        if not line_strip or is_noise(line_strip):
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
        if not line_strip or is_noise(line_strip):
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
        if not line_strip or is_noise(line_strip):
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


def tvbox_should_keep(group_name: str) -> bool:
    flat = re.sub(r"[\s·・•.．_\-]+", "", group_name)
    return any(
        flat.startswith(re.sub(r"[\s·・•.．_\-]+", "", k))
        for k in TVBOX_KEEP_GROUPS
    )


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


def tvbox_out_group_name(name: str) -> str:
    for kw, fixed in TVBOX_RENAME.items():
        if kw in name:
            return fixed
    return name


def extract_cctv_migu(file_path: str) -> list[str]:
    lines = read_lines(file_path)
    if lines is None:
        print(f"⚠️ 文件 {file_path} 不存在，跳过 tvbox 分组")
        return []
    groups = parse_tvbox_groups(lines)
    hits = [g for g in groups if tvbox_should_keep(g["name"])]
    if not hits:
        print(f"⚠️ {file_path} 里没有白名单分组，跳过")
        return []
    chosen = []
    chosen_names = set()
    for g in hits:
        out_name = tvbox_out_group_name(g["name"])
        if out_name in chosen_names:
            continue
        chosen_names.add(out_name)
        chosen.append((g, out_name))
        if len(chosen) == 3:
            break
    out = []
    for g, out_name in chosen:
        if out_name != g["name"]:
            print(f"分组改名：{g['name']} → {out_name}")
        out.append(f"{out_name},#genre#")
        out.extend(g["rows"])
    print(f"{file_path} 提取 {len(chosen)} 个分组")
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
        if not line_strip or is_noise(line_strip):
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
        print(f"⚠️ {src} 里没有「{ZB_EXTRA_GROUP}」分组，跳过并入")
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


def merge_zhibo_into_stable(lines: list[str]) -> list[str]:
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
    out = []
    for name, urls in rows:
        out += [f"{name},{u}" for u in urls]
    for name, urls in new_rows:
        out += [f"{name},{u}" for u in urls]
    lines = lines[: gs + 1] + out + lines[ge:]
    print(f"「{ZB_EXTRA_GROUP}」并入「{ZB_EXTRA_TARGET}」：同名频道 {hit_channels} 个（并入 {hit_sources} 条源），新增频道 {len(new_rows)} 个")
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


def process_speed_test_block(lines: list[str]) -> list[str]:
    out = []
    i = 0
    while i < len(lines):
        l = lines[i].strip()
        if l in SPEED_TEST_GROUPS:
            out.append(lines[i])
            i += 1
            block = []
            seen_set = set()
            while i < len(lines):
                next_line = lines[i].strip()
                if next_line.endswith(",#genre#"):
                    break
                if next_line not in seen_set:
                    seen_set.add(next_line)
                    block.append(lines[i])
                i += 1
            ok_block = batch_check_urls(block)
            print(f"✅ {l}：去重+并发测速后保留 {len(ok_block)} / {len(block)}")
            out.extend(ok_block)
        else:
            out.append(lines[i])
            i += 1
    return out


def sort_aliyun_block(lines: list[str]) -> list[str]:
    """遍历整个列表，找到稳定源·阿里云服分组并排序"""
    out = []
    i = 0
    while i < len(lines):
        l = lines[i].strip()
        if l == "稳定源·阿里云服,#genre#":
            out.append(lines[i])
            i += 1
            block = []
            while i < len(lines):
                next_line = lines[i].strip()
                if next_line.endswith(",#genre#"):
                    break
                block.append(lines[i])
                i += 1
            sorted_block = process_aliyun_group(block)
            out.extend(sorted_block)
        else:
            out.append(lines[i])
            i += 1
    return out


def main():
    if "--check" in sys.argv[1:]:
        check_tvbox_groups(TVBOX_FILE)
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
    final = merge_zhibo_into_stable(final)

    final, m3u_text = apply_group_ua(final)
    if m3u_text:
        with open(UA_M3U_FILE, "w", encoding="utf-8", newline="\n") as f:
            f.write(m3u_text)
        print(f"已生成带 UA 的播放列表：{UA_M3U_FILE}")

    final = apply_group_rename(final)

    def inject_live_tvbox_1(final_lines: list[str]) -> list[str]:
        """
        读取 live_tvbox-1.txt
        里面的【备用央视】全部放到 备用·央视频道,#genre# 分组头部
        里面的【备用卫视】全部放到 备用·卫视频道,#genre# 分组头部
        保持各自内部原有顺序
        """
        inject_file = "live_tvbox-1.txt"
        src_lines = read_lines(inject_file)
        if src_lines is None:
            print(f"⚠️ {inject_file} 不存在，跳过注入")
            return final_lines

        inject_cctv = []
        inject_ws = []
        in_cctv = False
        in_ws = False
        for s in src_lines:
            s_strip = s.strip()
            if s_strip == "备用·央视频道,#genre#":
                in_cctv = True
                in_ws = False
                continue
            elif s_strip == "备用·卫视频道,#genre#":
                in_cctv = False
                in_ws = True
                continue
            elif s_strip.endswith(",#genre#"):
                in_cctv = False
                in_ws = False
                continue

            if in_cctv and "," in s_strip:
                inject_cctv.append(s)
            elif in_ws and "," in s_strip:
                inject_ws.append(s)

        out = []
        i = 0
        while i < len(final_lines):
            line = final_lines[i]
            s = line.strip()
            out.append(line)
            i += 1

            if s == "备用·央视频道,#genre#":
                out.extend(inject_cctv)
                while i < len(final_lines):
                    nxt = final_lines[i].strip()
                    if nxt.endswith(",#genre#"):
                        break
                    out.append(final_lines[i])
                    i += 1
            elif s == "备用·卫视频道,#genre#":
                out.extend(inject_ws)
                while i < len(final_lines):
                    nxt = final_lines[i].strip()
                    if nxt.endswith(",#genre#"):
                        break
                    out.append(final_lines[i])
                    i += 1
        print(f"✅ 注入：备用央视 {len(inject_cctv)} 条，备用卫视 {len(inject_ws)} 条")
        return out


    # 稳定源·阿里云服 CCTV 固定顺序排序
    final = sort_aliyun_block(final)

    # 注入 live_tvbox-1.txt 的备用源
    final = inject_live_tvbox_1(final)

    # 备用两个分组：去重 + 并发测速剔除无效源
    final = process_speed_test_block(final)

    with open(OUTPUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(final) + "\n")
    print(f"\n✅ 合并完成！总条数：{len(final)}")
    print(f"输出文件：{OUTPUT}")


if __name__ == "__main__":
    main()
