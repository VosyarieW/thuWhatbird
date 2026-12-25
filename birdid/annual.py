"""Transient import of one observer's checklist detail rows. No session or model access."""
import csv
import io
import re
from collections import Counter
from datetime import date, timedelta
from html.parser import HTMLParser
from unicodedata import normalize

import xlrd

from .campus import INDEX

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 30000
MAX_COLS = 128
HEADERS = {
    "date": "观测日期 观察日期 观鸟日期 记录日期 调查日期 观测起始时间 记录开始时间 日期 观测时间 观察时间 观鸟时间 开始时间 观测开始时间 记录时间 date observationdate",
    "place": "观测地点 观察地点 观鸟地点 记录地点 地点 地址 观鸟地址 观察地址 观测点 观鸟点 观测地点名称 观测点名称 观测地址 地点名称 热点名称 location locationname locality",
    "cn": "鸟种中文名 鸟种名称 鸟种名 中文名 中文名称 鸟名 物种中文名 物种名称 鸟种中文名称 物种名 物种 鸟种 种名 commonname species",
    "sci": "学名 拉丁名 鸟种学名 科学名 scientificname",
    "count": "数量 只数 个体数 数量只 鸟种数量 count observationcount howmany",
    "id": "报告编号 报告id 清单编号 观测报告编号 记录单编号 submissionid checklistid samplingeventidentifier",
    "time": "开始时间 时间 time starttime",
    "region": "省 省份 市 城市 区县 区县名 county stateprovince",
}
DISTINCT = ("近春园", "水木清华", "工字厅", "清华学堂", "照澜院", "荷塘月色亭", "紫荆公寓区")
OUT = re.compile(r"附中|附属|附校|附幼|附高|校区外|校门外|清华大学城|清华大学出版社|清华大学科技园|附小|校外|门外|大学外|科技园|清华园站|清华东路|深圳|新竹|台湾|台灣|五道口|颐和园|圆明园|北京大学|玉泉路|医院|地铁|shenzhen|hsinchu|highschool|taiwan|outside", re.I)


def norm(s):
    return re.sub(r"[\s_()（）/.-]+", "", normalize("NFKC", str(s)).casefold())


def location(raw, region=""):
    label = re.sub(r"\s+", " ", raw.strip())
    s = norm(label)
    if not s or OUT.search(s + norm(region)) or len(label) > 120:
        return "out", ""
    if re.search("上海|天津|河北省|重庆|广州|四川|广东|浙江|南京|山东|江苏|武汉|西安", s + region):
        return "out", ""
    s = re.sub(r"^(?:中国)?(?:北京市?)?(?:海淀区?)?", "", s)
    inside = re.match(r"^(?:清华大学|清华园|tsinghuauniversity|tsinghuacampus)", s)
    tail = s[inside.end():].strip("·,，:：—–") if inside else s
    if inside and (not tail or tail in {"校园", "校内", "本部", "主校区", "campus", "beijing", "北京", "海淀区"}):
        return "in", "清华大学"
    if re.search(r"附近|周边|对面|旁边|外侧|停车场|公交|路口|门口|公寓外|near", tail):
        return "review", label
    if tail in {"近春园", "水木清华", "照澜院"}:
        return "in", tail
    if tail in INDEX or tail in {"近春园荷花池", "清华园", "清华大学"}:
        if inside or tail.startswith(DISTINCT):
            matches = {row["name"] for row in INDEX.get(tail, [])}
            return "in", next(iter(matches)) if len(matches) == 1 else tail
        return "review", label
    if inside or s in {"清华", "tsinghua"} or any(x in s for x in DISTINCT):
        return "review", label
    return "out", ""


class Table(HTMLParser):
    """Some exports with an .xls suffix are HTML tables. Read only text cells."""
    def __init__(self):
        super().__init__()
        self.rows = []
        self.cell = False

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.rows.append([])
            self.cell = False
        if tag in ('td', 'th') and self.rows:
            self.rows[-1].append('')
            self.cell = True

    def handle_data(self, data):
        if self.cell:
            self.rows[-1][-1] += data

    def handle_endtag(self, tag):
        if tag in ('td', 'th', 'tr'):
            self.cell = False


def read_rows(data):
    if data.startswith(b'PK'):
        raise ValueError("暂不支持 XLSX，请另存为 CSV 或 Excel 97–2003 XLS。")
    if data.startswith((bytes.fromhex("D0CF11E0"), b'\x09\x08')):
        book = xlrd.open_workbook(file_contents=data, on_demand=True, ragged_rows=True)
        try:
            sheet = book.sheet_by_index(0)
            if sheet.ncols > MAX_COLS or sheet.nrows > MAX_ROWS + 10:
                raise ValueError("工作表过大，请分开导入。")
            for i in range(sheet.nrows):
                row = []
                for cell in sheet.row(i):
                    value = cell.value
                    if cell.ctype == xlrd.XL_CELL_DATE:
                        try:
                            value = xlrd.xldate_as_datetime(value, book.datemode).isoformat()
                        except (ValueError, OverflowError):
                            value = ""
                    elif isinstance(value, float) and value.is_integer():
                        value = int(value)
                    row.append(str(value))
                yield row
        finally:
            book.release_resources()
        return
    try:
        text = data.decode("utf-16" if data.startswith((b'\xff\xfe', b'\xfe\xff')) else "utf-8-sig")
    except UnicodeError:
        text = data.decode("gb18030")
    if re.search(r"<table\b", text[:4096], re.I) and text.lstrip().startswith("<"):
        table = Table()
        table.feed(text)
        yield from table.rows
    else:
        sample = text[:4096]
        header = next((line for line in sample.splitlines()[:10]
                       if any(k in norm(line) for k in HEADERS["date"].split())), sample)
        sep = max((",", "\t", ";"), key=header.count)
        yield from csv.reader(io.StringIO(text, newline=""), delimiter=sep, strict=True)


def day(value):
    s = value.strip().replace("年", "-").replace("月", "-").replace("日", "")
    s = re.split("[T ]", s)[0].replace("/", "-").replace(".", "-")
    try:
        if re.fullmatch(r"\d{8}", s):
            return date.fromisoformat(f"{s[:4]}-{s[4:6]}-{s[6:]}")
        if re.fullmatch(r"\d{5}", s):
            return date(1899, 12, 30) + timedelta(days=int(s))
        a, b, c = map(int, s.split("-"))
        return date(a, b, c) if a >= 1900 else date(c, a, b) if c >= 1900 else None
    except (ValueError, OverflowError):
        return None


def catalog(birds):
    names = {}
    for b in birds:
        for name in (b.name_cn, b.name_sci, b.name_en, *b.aliases):
            if name:
                names.setdefault(norm(name), set()).add(b.id)
    return {k: next(iter(v)) for k, v in names.items() if len(v) == 1}


def analyze(data, names):
    stats = Counter()
    rows, seen, events = [], set(), {}
    cols = {}
    for i, row in enumerate(read_rows(data)):
        if len(row) > MAX_COLS or i > MAX_ROWS + 10:
            raise ValueError("最多导入 3 万行、128 列。")
        if not cols:
            if i >= 10:
                break
            fields = [norm(v) for v in row]
            found = {k: [fields.index(h) for h in hints.split() if h in fields]
                     for k, hints in HEADERS.items()}
            if found["date"] and found["place"] and (found["cn"] or found["sci"]):
                cols = found
            continue
        if not any(s.strip() for s in row):
            continue
        stats["total"] += 1
        if stats["total"] > MAX_ROWS:
            raise ValueError("最多导入 3 万条记录。")

        def values(key):
            return [row[j].strip() for j in cols[key] if j < len(row) and row[j].strip()]

        def get(key):
            return next(iter(values(key)), "")

        status, place = location(get("place"), "".join(values("region")))
        if status == "out":
            stats["outside"] += 1
            continue
        when = day(get("date"))
        if not when or not 1900 <= when.year <= 2100:
            stats["invalid"] += 1
            continue
        ids = {names[norm(v)] for v in values("cn") + values("sci") if norm(v) in names}
        if len(ids) != 1:
            stats["unknown"] += 1
            continue
        bird = ids.pop()
        count = get("count")
        if count in ("0", "0.0"):
            stats["invalid"] += 1
            continue
        qty = int(count) if re.fullmatch(r"[1-9][0-9]{0,6}", count) else None
        parts = re.split(r"[T ]", get("date"), maxsplit=1)
        stamp = get("time") or (parts[1] if len(parts) > 1 else "")
        key = (when.isoformat(), place, get("id") or stamp)
        event = events.setdefault(key, len(events))
        if (event, bird) in seen:
            stats["duplicates"] += 1
            continue
        seen.add((event, bird))
        rows.append([when.isoformat(), place, bird, qty, event, status])
    if not cols:
        raise ValueError("前 10 行未找到日期、地点、鸟种或学名。请导入逐种明细，或参考 CSV 模板。")
    return {"rows": rows, "stats": stats}
