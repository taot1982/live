# -*- coding: utf-8 -*-
"""
提取 live_tvbox.txt 里面包含【组播】的分组
按频道名称区分：备用·央视频道 / 备用·卫视频道
保留原出现顺序，无测速
时间戳没变：更新时间戳标记、touch输出文件，不重写内容
输出 live_tvbox-1.txt
"""
import re
import os

IN_FILE = "live_tvbox.txt"
OUT_FILE = "live_tvbox-1.txt"
MtimeFile = ".last_mtime"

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


def touch_file(filepath):
    """更新文件修改时间"""
    if os.path.exists(filepath):
        os.utime(filepath)


def main():
    if not os.path.exists(IN_FILE):
        print(f"{IN_FILE} 不存在，退出")
        return

    current_mtime = os.path.getmtime(IN_FILE)
    last_mtime = 0
    if os.path.exists(MtimeFile):
        with open(MtimeFile, "r", encoding="utf-8") as f:
            try:
                last_mtime = float(f.read().strip())
            except:
                last_mtime = 0

    # ========== 源文件时间没变化 ==========
    if abs(current_mtime - last_mtime) < 0.01:
        print("live_tvbox.txt 修改时间戳未变动，仅刷新文件时间，不重新生成内容")
        # 重点：同步更新标记文件 + touch输出文件，制造git变更
        with open(MtimeFile, "w", encoding="utf-8") as f:
            f.write(str(current_mtime))
        touch_file(OUT_FILE)
        return

    # ========== 源文件更新，正常重新解析生成 ==========
    print(f"时间戳发生变化，开始处理：last={last_mtime}, now={current_mtime}")
    with open(MtimeFile, "w", encoding="utf-8") as f:
        f.write(str(current_mtime))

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


if __name__ == "__main__":
    main()
