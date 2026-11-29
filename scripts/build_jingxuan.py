#!/usr/bin/env python3
"""影视盒·精选：把上游大配置（niubihu）收敛成一份分好组、排好序的单仓配置。

- 只保留能直接看的视频站：去掉网盘/磁力（要登录或下载）、听书/FM/戏曲/课堂等非影视、配置中心/推送/本地等工具项。
- 站名统一成「分组·名字」，分组顺序：综合 → 4K → 海外 → 动漫 → 短剧 → 官方 → 体育 → 少儿 → 资源站(备用)。
- 组内顺序按电视实测搜索命中次数（tvbox/ranking.json，由 tools/site_hits.py 在电视上测得），没测到的排后面。
- spider/parses/rules 等原样沿用上游，所以上游更新 jar 时这里每天自动跟上。
输出：tvbox/jingxuan.json
"""
import json, os, re, sys, urllib.parse, urllib.request

UP = "https://fastly.jsdelivr.net/gh/niubihu1/tvbox@main/1.json"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "tvbox", "jingxuan.json")
RANK = os.path.join(ROOT, "tvbox", "ranking.json")  # 可选：只用于组内排序，不删站

GROUPS = ["综合", "4K", "海外", "动漫", "短剧", "官方", "体育", "少儿", "资源站"]
ICON = {"综合": "🎬", "4K": "💎", "海外": "🌏", "动漫": "🎌", "短剧": "📱", "官方": "📺", "体育": "⚽", "少儿": "🧸", "资源站": "🗂"}

DROP_API = re.compile(r"csp_(Pan|PanWebShare|PanSou|New6v|JianPian|MeijuMi|Xunlei8|DianYingG|Config|LocalFile|YGP|Push|AppXBW|Djuu|QingtingFM|Ting|AppLY|FirstAid|YST|AppCarHome|AppDODO|AppSHOWTV|AppMEETGO|AppTVZZANG|SeedHub|BanYunDao|AiPan|Yidong4K|Wogg|4KZhinan|HDmoli|Jike|ShuangXing|RenRen)", re.I)
DROP_WORD = re.compile(r"小学|初中|高中|阿里|夸克|百度|迅雷|天翼|PikPak|115|UC|盘搜|找资源|登录|扫码|网盘|云盘|磁力|听书|FM|DJ|戏曲|音乐|相声|小品|课堂|急救|养生|汽车|朝鲜族|游戏|推送|本地|预告|配置中心|搜索|合集")


def group_of(s):
    n, api = s.get("name", ""), str(s.get("api", ""))
    if s.get("type") == 1:
        return "资源站"
    if "短剧" in n or "Short" in api:
        return "短剧"
    if "动漫" in n or "Anime" in api or "Dm84" in s.get("key", ""):
        return "动漫"
    if "体育" in n or "Sport" in api:
        return "体育"
    if "知识" in n or any(k in api for k in ("TongQu", "TuXiaoBei", "BeiLeHu")):
        return "少儿"
    if "官方" in n:
        return "官方"
    if any(k in n for k in ("韩", "独播", "TVB", "无线")) or any(k in api for k in ("Hxq", "Duboku", "AppTVB")):
        return "海外"
    if "4K" in n or "蓝光" in n:
        return "4K"
    return "综合"


def clean(name):
    name = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", "", name)
    name = re.sub(r"[┃|｜┆•\[\]【】()（）]", " ", name)
    for w in ("免扫2K", "免扫4K", "Emby免扫4K", "影视", "采集", "资源", "秒播", "在线", "BPQ", "2K", "4K"):
        name = name.replace(w, " ")
    name = re.sub(r"\s+", " ", name).strip()
    return name.split(" ")[0] if name else "站点"


# 补充仓：基础仓之外再并入这些仓里「基础仓没有的站」，保证资源量；每个站带上自己仓的 jar，相对路径转绝对。
EXTRA = [
    ("高天", "https://fastly.jsdelivr.net/gh/gaotianliuyun/gao@master/js.json"),
    ("qist", "https://fastly.jsdelivr.net/gh/qist/tvbox@master/jsm.json"),
    ("真心", "https://www.252035.xyz/z/FongMi.json"),
    ("PG", "https://www.252035.xyz/p/jsm.json"),
    ("东篱", "https://fastly.jsdelivr.net/gh/chitue/dongliTV@main/api.json"),
    ("香雅情", "https://fastly.jsdelivr.net/gh/xyq254245/xyqonlinerule@main/XYQTVBox.json"),
]
PLUS_JS_MAX = 40
EXTRA_DROP = re.compile(r"應用商店|应用商店|请勿|AList|玩偶|评书|Nostr|路飞|茉莉|广告|弹幕|TG|Youtube|YouTube|书籍|KTV|MV|酷狗|音频|直播|^搜索|豆瓣|配置|推送|PikPak|Samba|Emby|Alist|alist|纸条|紙條")

EXTRA_API = re.compile(r"wogg|quark|aliyun|alist|aliyundrive|\\bpan|pan_|panta|115|pikpak|xunlei|tianyi|123pan|lanzou|cloud189|baidu.*pan|magnet|cili")


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "okhttp/3.12.13"})
    raw = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "ignore")
    raw = re.sub(r"^\s*//.*$", "", raw, flags=re.M)
    return json.loads(raw)


def load_up():
    return fetch(UP)


def absol(v, base):
    if isinstance(v, str) and v.startswith("./"):
        return urllib.parse.urljoin(base, v)
    return v


def extra_sites():
    out = []
    for tag, url in EXTRA:
        try:
            d = fetch(url)
        except Exception as e:
            print("skip", tag, e)
            continue
        spider = d.get("spider")
        if isinstance(spider, str):
            path, _, rest = spider.partition(";")
            spider = absol(path, url) + (";" + rest if rest else "")
        for s in d.get("sites", []):
            s = dict(s)
            for k in ("api", "ext", "jar"):
                s[k] = absol(s.get(k), url)
            if s.get("ext") is None:
                s.pop("ext")
            if s.get("jar") is not None:
                continue  # 自带独立 jar 的站同样不并入（内存）
            s.pop("jar", None)
            if True:
                if str(s.get("api", "")).startswith("csp_"):
                    continue  # 别的仓的 jar 爬虫不并入：电视只有 1GB，多加载几个 jar 搜索时会 OOM 崩溃（实测）
            s["_src"] = tag
            out.append(s)
    return out


SEARCH_GROUPS_ALWAYS = ("动漫", "海外", "资源站")


def assemble(d, home, keep, rank, limit_search=False):
    sites = [home] if home else []
    used = set()
    for g in GROUPS:
        lst = sorted(keep[g], key=lambda s: -rank.get(s.get("name", ""), -1))
        for s in lst:
            s = dict(s); s.pop("_src", None)
            orig = s.get("name", "")
            base = clean(s.get("name", ""))
            nm = f"{ICON[g]} {g}·{base}"
            i = 2
            while nm in used:
                nm = f"{ICON[g]} {g}·{base}{i}"; i += 1
            used.add(nm)
            s = dict(s, name=nm)
            if limit_search and rank and g not in SEARCH_GROUPS_ALWAYS and s.get("searchable", 1) != 0:
                # 电视 1GB：搜索是所有可搜站同时并发（~190 线程），128 站全搜会 OOM 崩溃（实测 3 次）。
                # 只让「电视实测搜热门片有结果」的站参与搜索；其余站不删，左上角照样能进去看。
                s["searchable"] = 1 if rank.get(orig, 0) > 0 else 0
                s["quickSearch"] = s["searchable"]
            sites.append(s)
    out = {k: v for k, v in d.items() if k != "sites"}
    out["sites"] = sites
    out.pop("logo", None)
    return out


def main():
    # 拆成两份（主仓默认 + 扩展仓备用），各自体量与 niubihu 原版相当。
    # 注：电视上搜索崩溃实测与站点数无关（6 站小仓内存曲线一样），是连续搜索时上一次的线程还没释放；
    # 所以不再限制哪些站可搜（limit_search=False）。
    # jingxuan.json = 主仓（niubihu 精简，~130 站，默认）；jingxuan-plus.json = 扩展仓（其他 6 个仓里主仓没有的站）。
    d = load_up()
    rank = json.load(open(RANK)) if os.path.exists(RANK) else {}
    home, keep, plus = None, {g: [] for g in GROUPS}, {g: [] for g in GROUPS}
    seen = set()
    for s in d["sites"]:
        if s.get("key") == "豆瓣":
            home = dict(s, name="🔥 首页·豆瓣热播")
            continue
        api, n = str(s.get("api", "")), s.get("name", "")
        if DROP_API.search(api) or DROP_WORD.search(n):
            continue
        g = group_of(s)
        seen.add((g, clean(n)))
        keep[g].append(s)
    for s in extra_sites():
        api, n = str(s.get("api", "")), s.get("name", "")
        blob = (api + " " + str(s.get("ext", ""))).lower()
        if DROP_API.search(api) or DROP_WORD.search(n) or EXTRA_DROP.search(n) or EXTRA_API.search(blob):
            continue
        g = group_of(s)
        k = (g, clean(n))
        if k in seen:
            continue
        seen.add(k)
        s["key"] = f"{s.pop('_src')}_{s.get('key', n)}"
        plus[g].append(s)
    # js(drpy) 站每个都要起一个 QuickJS 运行时，电视上 147 个 js 站搜两次就 OOM（实测），限量
    njs = 0
    for g in GROUPS:
        kept = []
        for s in plus[g]:
            if ".js" in str(s.get("api", "")):
                njs += 1
                if njs > PLUS_JS_MAX:
                    continue
            kept.append(s)
        plus[g] = kept
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    for path, k, lim in ((OUT, keep, False), (OUT.replace(".json", "-plus.json"), plus, False)):
        json.dump(assemble(d, home, k, rank, lim), open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(os.path.basename(path), sum(len(v) for v in k.values()), {g: len(k[g]) for g in GROUPS})


if __name__ == "__main__":
    main()
