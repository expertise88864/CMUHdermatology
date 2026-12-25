"""整理院方門診表上的醫師名單（姓名、科別、代號、固定看診時間、診間），存成 names.json。

由使用者自己執行；每頁間隔 2 秒，只讀公開的門診表，不登入、不送表單、不碰病人資料。
讀過的頁面留在 pages 資料夾，7 天內再執行不會重新下載。
網站的 robots.txt 不允許時就停下來。用法：python collect.py
"""
import html
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request
import urllib.robotparser

SITE = "https://www.cmuh.cmu.edu.tw"
START = "/OnlineAppointment/AppointmentByDivision?flag=first"
AGENT = "cmuh-doctor-list/1.0"
GAP, MOST = 2.0, 260
HERE = pathlib.Path(__file__).resolve().parent
_LINK = re.compile(r"<a\b[^>]*?href\s*=\s*[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", re.I | re.S)
_CODE = re.compile(r"[=/]([A-Za-z]?\d{4,6})(?=[&#\"']|$)")
_NAME = re.compile(r"[\u4e00-\u9fff‧·]{2,6}")


def words(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def bare(name: str) -> str:
    """去掉括號裡的地點和最後的「門診」。"""
    name = re.sub(r"[（(].*?[)）]|、(?=$|[（(])", "", name).strip(" 、")
    return re.sub(r"(?<=科)門診$|門診時間表$", "", name).strip()


def departments(page: str) -> dict[str, str]:
    """依科別那一頁：門診表代碼 → 科別名稱。"""
    found: dict[str, str] = {}
    for href, inside in _LINK.findall(page):
        table = re.search(r"DymSchedule\?(?:[^\"']*&)?table=(\w+)", html.unescape(href), re.I)
        if table and (name := bare(words(inside))):
            found.setdefault(table[1], name)
    return found


def doctors(page: str) -> tuple[dict[str, str], list[str]]:
    """一科的門診表：代號 → 姓名；還有看不出代號的連結，用來修正程式。"""
    found, odd = {}, []
    for table in re.findall(r"<table\b.*?</table>", page, re.I | re.S):
        for href, inside in _LINK.findall(table):
            name = re.split(r"[（(\s]", words(inside))[0]
            if not _NAME.fullmatch(name) or name.endswith(("門診", "停診", "休診", "約診")):
                continue
            code = _CODE.search(html.unescape(href))
            if code:
                found[code[1].upper()] = name
            else:
                odd.append(f"{name} {href}")
    return found, odd


def full(code: str) -> str:
    """門診表把 D34899 寫成 34899；六位數的代號本來就沒有 D。"""
    code = code.upper()
    return f"D{code}" if code.isdigit() and len(code) < 6 else code


def sessions(page: str) -> list[tuple[str, int, str, str]]:
    """門診表上每一格：（代號, 星期幾 1–6, 時段, 那一格的字）。"""
    out = []
    for table in re.findall(r"<table\b.*?</table>", page, re.I | re.S):
        part = ""
        for row in re.split(r"<tr\b", table, flags=re.I)[1:]:
            head = re.search(r"<th\b[^>]*>(.*?)</th>", row, re.I | re.S)
            part = next((p for p in ("上午", "下午", "晚上") if head and p in words(head[1])), part)
            for day, cell in enumerate(re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.I | re.S), 1):
                for piece in re.split(r"(?=<a\b)", cell, flags=re.I):
                    link = _LINK.search(piece)
                    code = link and _CODE.search(html.unescape(link[1]))
                    if code and part and day <= 7:
                        out.append((full(code[1]), day, part, words(piece)))
    return out


def kept(name: str, path: str) -> str:
    """七天內讀過的頁面用留在電腦裡的那一份。"""
    file = HERE / "pages" / f"{name}.html"
    if file.exists() and time.time() - file.stat().st_mtime < 7 * 86400:
        return file.read_text(encoding="utf-8")
    time.sleep(GAP)
    page = read(path)
    file.parent.mkdir(exist_ok=True)
    file.write_text(page, encoding="utf-8")
    return page


def read(path: str) -> str:
    request = urllib.request.Request(SITE + path, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(request, timeout=20) as answer:
        return answer.read().decode("utf-8", "replace")


def main() -> int:
    rules = urllib.robotparser.RobotFileParser()
    rules.parse(read("/robots.txt").splitlines())
    if not rules.can_fetch(AGENT, SITE + START):
        print("院方網站現在不允許程式讀取這些頁面，已停止。")
        return 1
    index = kept("index", START)
    tables = departments(index)
    more = dict.fromkeys(html.unescape(link) for link in re.findall(r'href="(/OnlineAppointment/AppointmentByDivision[^"#]*)"', index))
    for n, path in enumerate([path for path in more if path != START][:6], 1):       # 兒童醫院等另外列的科別
        if rules.can_fetch(AGENT, SITE + path):
            try:
                tables = departments(kept(f"index{n}", path)) | tables
            except OSError:
                print(f"另一頁科別（{path}）沒讀到，先略過。")
    print(f"找到 {len(tables)} 張門診表，大約需要 {max(1, round(len(tables) * (GAP + 0.6) / 60))} 分鐘。", flush=True)
    people: dict[str, dict] = {}
    odd: list[str] = []
    missed: list[str] = []
    for n, (table, dep) in enumerate(list(tables.items())[:MOST], 1):
        try:
            page = kept(table, f"/OnlineAppointment/DymSchedule?table={table}&flag=first")
            found, strange = doctors(page)
        except urllib.error.HTTPError as error:
            if error.code in (401, 403, 429):
                print(f"院方網站拒絕讀取（{error.code}），已停止。")
                return 1
            missed.append(dep)
            continue
        except OSError:
            missed.append(dep)
            continue
        odd += strange
        for code, name in {full(code): name for code, name in found.items()}.items():
            person = people.setdefault(code, {"id": code, "name": name, "deps": [], "when": []})
            if dep not in person["deps"]:
                person["deps"].append(dep)
        for code, day, part, text in sessions(page):
            if code in people and [day, part, dep, text] not in people[code]["when"]:
                people[code]["when"].append([day, part, dep, text])
        print(f"{n}/{len(tables)}　{dep}　{len(found)} 位", flush=True)
    if odd:
        (HERE / "doctor_list_unknown.txt").write_text("\n".join(dict.fromkeys(odd)), encoding="utf-8")
    (HERE / "departments.json").write_text(json.dumps(tables, ensure_ascii=False, indent=1), encoding="utf-8")
    if not people:
        print("沒有讀到醫師，頁面格式可能不同。請告訴 Claude，它會照 doctor_list_unknown.txt 修正。")
        return 1
    names = [{"id": p["id"], "name": p["name"], "dep": "、".join(p["deps"]), "when": p["when"]} for p in people.values()]
    (HERE / "names.json").write_text(json.dumps(names, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"完成：{len(names)} 位醫師、{len(tables) - len(missed)} 科。" + (f"沒讀到：{'、'.join(missed)}" if missed else ""))
    return 1 if missed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
