"""兒童醫院網站上的門診表：姓名、科別、代號、看診時間，存成 names_child.json。

規矩和 collect.py 相同：先看網站允不允許，一次一頁、每頁隔兩秒，被拒絕就停；不登入、不碰病人資料。
讀過的頁面留在 pages_child 資料夾，7 天內再執行不會重新下載。
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser

import collect as main_list

START = "/Service/OnlineAppointment"
MOST = 70
_FOLLOW = re.compile(r"DymSchedule|AppointmentByDivision", re.I)


def site() -> str:
    """網址會不會轉到 https，由網站決定。"""
    request = urllib.request.Request("http://cmuch.cmu.edu.tw/robots.txt", headers={"User-Agent": main_list.AGENT})
    try:
        with urllib.request.urlopen(request, timeout=20) as answer:
            rules.parse(answer.read().decode("utf-8", "replace").splitlines())
            return "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(answer.geturl()))
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        rules.parse([])                     # 沒有 robots.txt：沒有限制
        return "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(error.geturl()))


rules = urllib.robotparser.RobotFileParser()


def main() -> int:
    folder = main_list.HERE / "pages_child"
    folder.mkdir(exist_ok=True)
    try:
        main_list.SITE = site()
    except OSError as error:
        print(f"兒童醫院網站連不上或不允許讀取（{error}），已停止。")
        return 1
    host = urllib.parse.urlsplit(main_list.SITE).netloc
    waiting, seen, people = [(START, "")], {START}, {}
    n = 0
    while waiting and n < MOST:
        path, dep = waiting.pop(0)
        if not rules.can_fetch(main_list.AGENT, main_list.SITE + path):
            print(f"網站不允許讀取 {path}，略過。")
            continue
        file = folder / (re.sub(r"\W+", "_", path).strip("_")[:90] + ".html")
        if file.exists() and time.time() - file.stat().st_mtime < 7 * 86400:
            page = file.read_text(encoding="utf-8")
        else:
            time.sleep(main_list.GAP)
            try:
                page = main_list.read(path)
            except urllib.error.HTTPError as error:
                if error.code in (401, 403, 429):
                    print(f"兒童醫院網站拒絕讀取（{error.code}），已停止。")
                    return 1
                print(f"{path} 沒讀到（{error.code}）")
                continue
            except OSError:
                print(f"{path} 沒讀到")
                continue
            file.write_text(page, encoding="utf-8")
        n += 1
        found = main_list.sessions(page)
        names = {main_list.full(code): name for code, name in main_list.doctors(page)[0].items()}
        for code, name in names.items():
            person = people.setdefault(code, {"id": code, "name": name, "dep": [], "when": []})
            if dep and dep not in person["dep"]:
                person["dep"].append(dep)
            person["when"] += [[day, part, dep, text] for one, day, part, text in found if one == code]
        print(f"第 {n} 頁　{dep or '科別目錄'}　{len(names)} 位", flush=True)
        for link, label in re.findall(r"""<a\b[^>]*href=["']([^"']+)["'][^>]*>(.*?)</a>""", page, re.I | re.S):
            url = urllib.parse.urlsplit(urllib.parse.urljoin(main_list.SITE + path, html.unescape(link)))
            target = url.path + (f"?{url.query}" if url.query else "")
            if url.netloc == host and _FOLLOW.search(url.path) and target not in seen:
                seen.add(target)
                waiting.append((target, main_list.words(label)))
    (main_list.HERE / "names_child.json").write_text(
        json.dumps([p | {"dep": "、".join(p["dep"])} for p in people.values()], ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"完成：讀了 {n} 頁，{len(people)} 位醫師。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
