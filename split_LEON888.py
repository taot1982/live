# -*- coding: utf-8 -*-
"""
提取 live_tvbox.txt 里面包含【组播】的分组
按频道名称区分：备用·央视频道 / 备用·卫视频道
保留原出现顺序，输出 live_tvbox-1.txt
"""
import re

IN_FILE = "live_tvbox.txt"
OUT_FILE = "live_tvbox-1.txt"

CCTV_RE = re.compile(r"^\s*CCTV", re.IGNORECASE)
WEISHI_RE = re.compile(r"卫视")


def read_txt(path):
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            with open(path, "r", encoding=enc) as f:
                return f.read().splitlines()
        except UnicodeDecodeError:
            continue
    raise Exception("文件编码无法识别")


def main():
    lines = read_txt(IN_FILE)

    in_multicast_group = False
    cctv_list = []
    ws_list = []

    for line in lines:
        s = line.strip()
        if s.endswith(",#genre#"):
            group_name = s.replace(",#genre#", "")
            in_multicast_group = "组播" in group_name
            continue

        if not in_multicast_group:
            continue
        if "," not in s:
            continue

        name, url = s.split(",", 1)
        name = name.strip()

        if CCTV_RE.match(name):
            cctv_list.append(line)
        elif WEISHI_RE.search(name):
            ws_list.append(line)

    out = []
    out.append("备用·央视频道,#genre#")
    out.extend(cctv_list)
    out.append("备用·卫视频道,#genre#")
    out.extend(ws_list)

    with open(OUT_FILE, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")

    print(f"完成！备用·央视频道：{len(cctv_list)} 条，备用·卫视频道：{len(ws_list)} 条")
    print(f"输出：{OUT_FILE}")


if __name__ == "__main__":
    main()
