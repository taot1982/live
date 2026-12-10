import requests, re, os
from concurrent.futures import ThreadPoolExecutor, as_completed

TIMEOUT = 5
MAX_WORKERS = 20
PRIOR_DOMAIN = "http://go.kdsvip.top/"

def test_task(item):
    row, url = item
    try:
        r = requests.get(url, timeout=TIMEOUT, stream=True)
        if r.status_code < 400:
            return (row, True)
    except Exception:
        pass
    return (row, False)

def batch_filter(rows):
    tasks = [(r, r.split(",", 1)[1]) for r in rows]
    results_map = {}
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = [executor.submit(test_task, t) for t in tasks]
        for fut in as_completed(futures):
            row, ok = fut.result()
            results_map[row] = ok
    valid_rows = [r for r in rows if results_map.get(r, False)]
    return valid_rows

def cctv_sort_key(name):
    """支持CCTV5+，5+紧跟CCTV5"""
    m = re.match(r"CCTV(\d+)(\+?)", name)
    if m:
        num = int(m.group(1))
        plus_flag = 1 if m.group(2) == "+" else 0
        return (num, plus_flag)
    return (9999, 0)

def reorder_cctv(valid_list):
    """
    央视频道重排
    1. go.kdsvip.top域名全部放前列，内部按CCTV序号升序
    2. 其余源后置，同样CCTV序号升序
    """
    priority_group = []
    normal_group = []
    for line in valid_list:
        _, url = line.split(",", 1)
        if url.startswith(PRIOR_DOMAIN):
            priority_group.append(line)
        else:
            normal_group.append(line)
    # 两组分别执行CCTV排序
    priority_group.sort(key=lambda x: cctv_sort_key(x.split(",")[0]))
    normal_group.sort(key=lambda x: cctv_sort_key(x.split(",")[0]))
    return priority_group + normal_group

def main():
    input_file = "tmp_all.txt"
    output_file = "ZB.TXT"
    if not os.path.exists(input_file):
        print(f"[ERROR] 输入文件 {input_file} 不存在，直接退出")
        return

    lines_all = open(input_file, "r", encoding="utf-8").read().splitlines()
    out = []
    in_cctv = False
    in_weishi = False
    buf_cctv = []
    buf_weishi = []

    for ln in lines_all:
        ln_strip = ln.strip()
        if ln_strip == "":
            out.append(ln)
            continue
        # 遇到任意分组标记，先处理上一个正在收集的分组
        if ln.endswith(",#genre#"):
            if in_cctv:
                valid = batch_filter(buf_cctv)
                final_lines = reorder_cctv(valid)
                out.extend(final_lines)
                buf_cctv.clear()
                in_cctv = False
            if in_weishi:
                valid = batch_filter(buf_weishi)
                out.extend(valid)
                buf_weishi.clear()
                in_weishi = False
            # 开启新分组标记
            if ln == "央视频道,#genre#":
                in_cctv = True
            elif ln == "卫视频道,#genre#":
                in_weishi = True
            out.append(ln)
            continue
        # 收集频道行
        if in_cctv:
            buf_cctv.append(ln)
            continue
        if in_weishi:
            buf_weishi.append(ln)
            continue
        # 其他分组原样输出
        out.append(ln)

    # 文件末尾兜底收尾分组
    if in_cctv and buf_cctv:
        valid = batch_filter(buf_cctv)
        final_lines = reorder_cctv(valid)
        out.extend(final_lines)
    if in_weishi and buf_weishi:
        valid = batch_filter(buf_weishi)
        out.extend(valid)

    with open(output_file, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    os.remove(input_file)

if __name__ == "__main__":
    main()
