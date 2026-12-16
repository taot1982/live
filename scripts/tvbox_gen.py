#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import argparse, os, re, sys, urllib.request
from datetime import datetime, timezone, timedelta

DEFAULT_URL = "https://dotv.tmxk.kdns.fr/live.m3u?key=LEON888"
UA = "okhttp/6.0"
OUT_NAME = "live_tvbox.txt"

DROP_NAMES = {"加入TG频道@tmxktg"}
DROP_GROUPS = {"📢 频道关注"}
DROP_GROUP_KEYWORDS = {"咪咕·体育", "江苏电信·组播","辽宁联通·组播"}
CARRY_OVER_KEYWORDS = ("稳定源",)
MULTICAST_KEYWORD = "组播"

# 固定央视排序
CCTV_ORDER = [
    "CCTV1", "CCTV2", "CCTV3", "CCTV4", "CCTV5", "CCTV5+",
    "CCTV6", "CCTV7", "CCTV8", "CCTV9", "CCTV10",
    "CCTV11", "CCTV12", "CCTV13", "CCTV14", "CCTV15", "CCTV17"
]
SOURCE_GROUP_NAME = "国内·🇨🇳央卫视频道❸"
TARGET_GROUP_NAME = "央视频·央视卫视"

def fetch(url, timeout=25, proxy=None):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http":proxy,"https":proxy}) if proxy else urllib.request.ProxyHandler({}))
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with opener.open(req, timeout=timeout) as r:
        raw = r.read()
    for enc in ("utf-8", "gb18030"):
        try: return raw.decode(enc)
        except Exception: pass
    return raw.decode("utf-8", "ignore")

def parse_m3u(text):
    items, cur = [], None
    for line in text.splitlines():
        s = line.strip()
        if not s: continue
        if s.startswith("#EXTINF"):
            g = re.search(r'group-title="([^"]*)"', s)
            name = s.rsplit(",",1)[-1].strip() if "," in s else ""
            cur = {"group": (g.group(1).strip() if g else "其他"), "name": name, "url": None}
            items.append(cur)
        elif not s.startswith("#") and cur and cur["url"] is None:
            cur["url"] = s
    return [i for i in items
        if i["url"] and i["name"]
        and i["name"] not in DROP_NAMES
        and i["group"] not in DROP_GROUPS
        and not any(k in i["group"] for k in DROP_GROUP_KEYWORDS)
        and "," not in i["name"]]

def dedup(items):
    seen, out = set(), []
    for i in items:
        key = (i["group"], i["name"], i["url"])
        if key not in seen:
            seen.add(key)
            out.append(i)
    print(f"[去重统计] 去重前：{len(items)} 条，去重后：{len(out)} 条")
    return out

def reorder_cn_chan(items):
    src_group_list = []
    target_origin = []
    rest = []
    for it in items:
        if it["group"] == SOURCE_GROUP_NAME:
            src_group_list.append(it)
        elif it["group"] == TARGET_GROUP_NAME:
            target_origin.append(it)
        else:
            rest.append(it)

    cctv_map = {}
    weishi_list = []
    # 宽松匹配：CCTV1 / CCTV-1 / CCTV 1 / CCTV1 HD
    for it in src_group_list:
        n = it["name"]
        found = None
        for cctv_key in CCTV_ORDER:
            pat = re.compile(rf'^{re.escape(cctv_key)}[ \-\+]?', re.IGNORECASE)
            if pat.match(n):
                found = cctv_key
                break
        if found:
            cctv_map[found] = it
            print(f"[匹配CCTV] {n} → {found}")
        else:
            weishi_list.append(it)
            print(f"[归入卫视] {n}")

    sorted_cctv = []
    for key in CCTV_ORDER:
        if key in cctv_map:
            sorted_cctv.append(cctv_map[key])

    new_target_group = sorted_cctv + weishi_list + target_origin
    for it in new_target_group:
        it["group"] = TARGET_GROUP_NAME

    return rest + new_target_group

def to_txt(items):
    gm, order = {}, []
    seen_g = set()
    for i in items:
        gm.setdefault(i["group"], []).append(i)
        if i["group"] not in seen_g:
            seen_g.add(i["group"])
            order.append(i["group"])
    out = []
    for g in order:
        out.append(f"{g},#genre#")
        out += [f"{x['name']},{x['url']}" for x in gm[g]]
    return "\n".join(out)+"\n"

def read_txt_groups(path):
    if not os.path.exists(path): return []
    groups, cur = [], None
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for raw in f:
                s = raw.strip()
                if not s: continue
                if s.endswith(",#genre#"):
                    cur = {"group": s[:-len(",#genre#")].strip(), "items": []}
                    groups.append(cur)
                elif cur and "," in s:
                    n,u = s.split(",",1)
                    if u.strip().lower().startswith("http"):
                        cur["items"].append((n.strip(), u.strip()))
    except Exception as e:
        print(f"[WARN] 读取原文件失败：{e}", file=sys.stderr)
    return groups

def carry_over_stable(items, prev_groups):
    have = {i["group"] for i in items}
    if any(k in g for g in have for k in CARRY_OVER_KEYWORDS):
        print("[稳定源] 本次上游下发新版稳定源，使用新源，抛弃旧稳定源", file=sys.stderr)
        return items
    new_items, order = items.copy(), [i["group"] for i in items]
    for g in prev_groups:
        gn = g["group"]
        if gn in have or not g["items"] or not any(k in gn for k in CARRY_OVER_KEYWORDS): continue
        pos = min(len(order), len(order)) if order else 0
        insert = [{"group": gn, "name": n, "url": u} for n,u in g["items"]]
        new_items[pos:pos] = insert
        order.insert(pos, gn)
        have.add(gn)
        print(f"[CARRY稳定源] 本次无「{gn}」，沿用旧文件 {len(g['items'])} 条", file=sys.stderr)
    return new_items

def carry_over_multicast(items, prev_groups):
    have = {i["group"] for i in items}
    new_items, order = items.copy(), [i["group"] for i in items]
    for g in prev_groups:
        gn = g["group"]
        if gn in have or not g["items"]:
            continue
        if MULTICAST_KEYWORD in gn and gn != MULTICAST_KEYWORD:
            pos = min(len(order), len(order)) if order else 0
            insert = [{"group": gn, "name": n, "url": u} for n,u in g["items"]]
            new_items[pos:pos] = insert
            order.insert(pos, gn)
            have.add(gn)
            print(f"[CARRY地方组播] 本次无「{gn}」，沿用旧文件 {len(g['items'])} 条", file=sys.stderr)
    return new_items

def write_file(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("SOURCE_URL", DEFAULT_URL))
    ap.add_argument("--proxy", default=os.environ.get("SOURCE_PROXY", ""))
    ap.add_argument("--out", default=".")
    ap.add_argument("--file", default=OUT_NAME)
    args = ap.parse_args()
    out_path = os.path.join(args.out, args.file)
    prev_groups = read_txt_groups(out_path)

    try:
        text = fetch(args.url, proxy=args.proxy or None)
    except Exception as e:
        print(f"[ERROR] 抓取上游失败：{e}", file=sys.stderr)
        return 1
    items = parse_m3u(text)
    if not items:
        print("[ERROR] 解析结果为空，上游格式可能变化", file=sys.stderr)
        return 1

    items = carry_over_stable(items, prev_groups)
    items = carry_over_multicast(items, prev_groups)
    items = dedup(items)          # 先去重
    items = reorder_cn_chan(items)# 再重组分组

    write_file(out_path, to_txt(items))
    ts = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")
    gm = {}
    for i in items: gm[i["group"]] = gm.get(i["group"],0)+1
    stable_cnt = sum(v for k,v in gm.items() if "稳定源" in k)
    multi_cnt = sum(v for k,v in gm.items() if MULTICAST_KEYWORD in k)
    print(
        f"更新时间：{ts}\n频道数：{len(items)}\n分组数：{len(gm)}\n"
        f"稳定源：{stable_cnt if stable_cnt else '无'}\n组播源：{multi_cnt if multi_cnt else '无'}\n输出：{out_path}"
    )
    return 0

if __name__ == "__main__":
    sys.exit(main())
