# -*- coding: utf-8 -*-
"""
提取 live_tvbox.txt 里面包含【组播】的分组（输出备用·央视频道 / 备用·卫视频道）
额外提取“央视频·央视卫视”分组，排在这两个分组后面
保留原出现顺序，无测速
时间戳没变：追加刷新注释，制造git变更，不改动频道内容
输出 live_tvbox-1.txt
"""
import re
import os
import time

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

    # 源文件没有变化：读取原有输出文件，只更新末尾刷新注释
    if abs(current_mtime - last_mtime) < 0.01:
        print("live_tvbox.txt 修改时间戳未变动，追加刷新注释触发git提交")
        if os.path.exists(OUT_FILE):
            lines = read_txt(OUT_FILE)
            # 过滤掉旧的刷新注释行
            lines = [x for x in lines if not x.startswith("# refresh:")]
        else:
            lines = []
        # 写入新的刷新注释
        lines.append(f"# refresh: {time.time()}")
        with open(OUT_FILE, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        # 更新标记文件
        with open(MtimeFile, "w", encoding="utf-8") as f:
            f.write(str(current_mtime))
        return

    # 源文件更新，正常重新解析生成频道
    print(f"时间戳发生变化，开始处理：last={last_mtime}, now={current_mtime}")
    with open(MtimeFile, "w", encoding="utf-8") as f:
        f.write(str(current_mtime))

    lines = read_txt(IN_FILE)
    in_multicast_group = False
    in_central_group = False
    cctv_list = []
    ws_list = []
    central_list = []

    for line in lines:
        s = line.strip()
        if s.endswith(",#genre#"):
            group_name = s.replace(",#genre#", "")
            in_multicast_group = "组播" in group_name
            in_central_group = (group_name == "央视频·央视卫视")
            continue

        if in_multicast_group:
            if "," not in s:
                continue
            name, url = s.split(",", 1)
            name = name.strip()
            if CCTV_RE.match(name):
                cctv_list.append(line)
            elif WEISHI_RE.search(name):
                ws_list.append(line)
        elif in_central_group:
            if "," not in s:
                continue
            central_list.append(line)

    out = []
    # 原来的两个分组不变
    out.append("备用·央视频道,#genre#")
    out.extend(cctv_list)
    out.append("备用·卫视频道,#genre#")
    out.extend(ws_list)
    # 新增：央视频·央视卫视，排在后面，内部顺序原样保留
    out.append("央视频·央视卫视,#genre#")
    out.extend(central_list)

    # 追加刷新注释
    out.append(f"# refresh: {time.time()}")

    with open(OUT_FILE, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")

    print(f"完成！备用·央视频道：{len(cctv_list)} 条，备用·卫视频道：{len(ws_list)} 条，央视频·央视卫视：{len(central_list)} 条")


if __name__ == "__main__":
    main()
