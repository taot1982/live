#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GitHub Actions 定时任务用：抓取上游 m3u 直播源 → 生成 TVBox / 影视仓 用的 live_tvbox.txt

特性：
  · 本次抓取抓到「稳定源」分组，则直接使用新版稳定源，丢弃旧的稳定源分组
  · 本次抓取没有「稳定源」分组时，自动沿用原文件里的这一组（位置也还原）
  · 所有含「组播」命名的分组强制保留；本次抓不到组播分组时，自动继承上一次的组播分组
  · 抓取/解析失败不写文件，仓库里保留上一版好数据
  · 组播分组不再后置排序，按上游原始顺序
  · 全部继承完成后全局一次性去重，彻底消除重复源
  · 新增：自动丢弃【江苏电信组播】整个分组
"""

import argparse
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone, timedelta

DEFAULT_URL = "https://dotv.tmxk.kdns.fr/live.m3u?key=LEON888"
UA = "okhttp/6.0"
OUT_NAME = "live_tvbox.txt"        # 若 workflow 里 git add 的是 live_tvbox_gw.txt，把这行改掉

DROP_NAMES = {"加入TG频道@tmxktg"}
DROP_GROUPS = {"📢 频道关注"}
# 这里增加 "江苏电信组播"，匹配分组名称包含该文字就全部丢弃
DROP_GROUP_KEYWORDS = {"咪咕·体育", "江苏电信组播"}

# 上游随机不下发这个组（同一地址连抓 5 次常有 3 次没有），本次缺了就沿用原文件里的
CARRY_OVER_KEYWORDS = ("稳定源",)
# 新增：组播关键词，缺了自动继承
MULTICAST_KEYWORD = "组播"


def fetch(url, timeout=25, proxy=None):
    if proxy:
        handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})]
    else:
        handlers = [urllib.request.ProxyHandler({})]
    opener = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with opener.open(req, timeout=timeout) as r:
        raw = r.read()
    for enc in ("utf-8", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "ignore")


def normalize_group(g):
    return g.strip() or "其他"


def parse_m3u(text):
    items, cur = [], None
    for raw in text.splitlines():
        s = raw.strip()
        if not s:
            continue
        if s.startswith("#EXTINF"):
            g = re.search(r'group-title="([^"]*)"', s)
            name = s.rsplit(",", 1)[-1].strip() if "," in s else ""
            cur = {"group": normalize_group(g.group(1) if g else ""), "name": name, "url": None}
            items.append(cur)
        elif not s.startswith("#"):
            if cur is not None and cur["url"] is None:
                cur["url"] = s
    return [
        i for i in items
        if i["url"] and i["name"]
        and i["name"] not in DROP_NAMES
        and i["group"] not in DROP_GROUPS
        and not any(k in i["group"] for k in DROP_GROUP_KEYWORDS)
        and "," not in i["name"]
    ]


def dedup(items):
    seen, out = set(), []
    for i in items:
        k = (i["group"], i["name"], i["url"])
        if k in seen:
            continue
        seen.add(k)
        out.append(i)
    print(f"[去重统计] 去重前：{len(items)} 条，去重后：{len(out)} 条")
    return out


# 移除原来组播挪到末尾的reorder，直接返回原顺序
def reorder(items):
    return items


def to_txt(items):
    gm = {}
    for i in items:
        gm.setdefault(i["group"], []).append(i)
    # 维持分组出现原始顺序
    group_order = []
    seen_g = set()
    for i in items:
        if i["group"] not in seen_g:
            seen_g.add(i["group"])
            group_order.append(i["group"])
    out = []
    for g in group_order:
        out.append(f"{g},#genre#")
        out += [f"{i['name']},{i['url']}" for i in gm[g]]
    return "\n".join(out) + "\n"


# ========== 新增：缺组时沿用原文件的那一组 ==========
def read_txt_groups(path):
    """读已有产物，切成 [{group, items:[(名, url)]}]，保留原顺序"""
    if not os.path.exists(path):
        return []
    groups, cur = [], None
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for raw in f:
                s = raw.strip()
                if not s:
                    continue
                if s.endswith(",#genre#"):
                    cur = {"group": s[: -len(",#genre#")].strip(), "items": []}
                    groups.append(cur)
                elif cur is not None and "," in s:
                    n, u = s.split(",", 1)
                    if u.strip().lower().startswith("http"):
                        cur["items"].append((n.strip(), u.strip()))
    except Exception as e:
        print(f"[WARN] 读取原文件失败：{e}", file=sys.stderr)
    return groups


def carry_over_stable(items, prev_groups):
    """
    【修改后逻辑】
    1. 如果本次上游已经包含稳定源分组 → 直接返回原items，丢弃旧稳定源
    2. 本次没有稳定源分组 → 才从旧文件补回稳定源
    """
    have = {i["group"] for i in items}
    # 判断当前抓取结果里面是否已经存在稳定源分组
    has_new_stable = any(kw in g for g in have for kw in CARRY_OVER_KEYWORDS)
    if has_new_stable:
        print(f"[稳定源] 本次上游下发了新版稳定源分组，使用新源，抛弃旧稳定源", file=sys.stderr)
        return items

    order = [i["group"] for i in items]
    new_items = items.copy()
    for idx, g in enumerate(prev_groups):
        name = g["group"]
        if name in have or not g["items"]:
            continue
        if not any(k in name for k in CARRY_OVER_KEYWORDS):
            continue
        pos = min(idx, len(order)) if order else 0
        insert_list = [{"group": name, "name": n, "url": u} for n, u in g["items"]]
        new_items[pos:pos] = insert_list
        order.insert(pos, name)
        have.add(name)
        print(f"[CARRY稳定源] 本次上游没有下发「{name}」，已沿用原文件里的 {len(g['items'])} 条源",
              file=sys.stderr)
    return new_items


def carry_over_multicast(items, prev_groups):
    """继承组播分组：本次不存在的组播分组，从旧文件补回"""
    have_groups = {i["group"] for i in items}
    order = [i["group"] for i in items]
    new_items = items.copy()
    for idx, g in enumerate(prev_groups):
        gname = g["group"]
        if gname in have_groups or not g["items"]:
            continue
        if MULTICAST_KEYWORD not in gname:
            continue
        pos = min(idx, len(order)) if order else 0
        insert_list = [{"group": gname, "name": n, "url": u} for n, u in g["items"]]
        new_items[pos:pos] = insert_list
        order.insert(pos, gname)
        have_groups.add(gname)
        print(f"[CARRY组播] 本次上游没有下发「{gname}」，已沿用原文件里的 {len(g['items'])} 条源",
              file=sys.stderr)
    return new_items


def write(path, text):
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
    # --no-multicast 保留参数入口，但内部不再生效，防止旧 workflow 报错
    ap.add_argument("--no-multicast", action="store_true")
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
        print("[ERROR] 解析结果为空，上游格式可能变了", file=sys.stderr)
        return 1

    # 先后继承：稳定源 → 组播，中间不去重！
    items = carry_over_stable(items, prev_groups)
    items = carry_over_multicast(items, prev_groups)

    # ✅ 全部继承完成，最后一次性全局去重
    items = dedup(items)

    items = reorder(items)

    write(out_path, to_txt(items))

    ts = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")
    gm = {}
    for i in items:
        gm[i["group"]] = gm.get(i["group"], 0) + 1
    stable = sum(n for g, n in gm.items() if "稳定源" in g)
    multicast = sum(n for g, n in gm.items() if MULTICAST_KEYWORD in g)

    print(
        f"更新时间：{ts} (UTC+8)\n"
        f"频道数：{len(items)}\n"
        f"分组数：{len(gm)}\n"
        f"稳定源：{'%d 个频道' % stable if stable else '无（原文件里也没有）'}\n"
        f"组播源：{'%d 个频道' % multicast if multicast else '无（原文件里也没有）'}\n"
        f"输出：{out_path}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())  # noqa
