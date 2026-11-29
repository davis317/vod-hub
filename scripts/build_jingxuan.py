#!/usr/bin/env python3
"""影视盒·精选：把上游大配置（niubihu）收敛成一份分好组、排好序的单仓配置。

- 只保留能直接看的视频站：去掉网盘/磁力（要登录或下载）、听书/FM/戏曲/课堂等非影视、配置中心/推送/本地等工具项。
- 站名统一成「分组·名字」，分组顺序：综合 → 4K → 海外 → 动漫 → 短剧 → 官方 → 体育 → 少儿 → 资源站(备用)。
- 组内顺序按电视实测搜索命中次数（tvbox/ranking.json，由 tools/site_hits.py 在电视上测得），没测到的排后面。
- spider/parses/rules 等原样沿用上游，所以上游更新 jar 时这里每天自动跟上。
输出：tvbox/jingxuan.json
"""
import json, os, re, sys, urllib.request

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


def load_up():
    raw = urllib.request.urlopen(UP, timeout=60).read().decode("utf-8")
    raw = re.sub(r"^\s*//.*$", "", raw, flags=re.M)
    return json.loads(raw)


def main():
    d = load_up()
    rank = json.load(open(RANK)) if os.path.exists(RANK) else {}
    home, keep = None, {g: [] for g in GROUPS}
    for s in d["sites"]:
        if s.get("key") == "豆瓣":
            home = dict(s, name="🔥 首页·豆瓣热播")
            continue
        api, n = str(s.get("api", "")), s.get("name", "")
        if DROP_API.search(api) or DROP_WORD.search(n):
            continue
        g = group_of(s)
        keep[g].append(s)
    sites = [home] if home else []
    used = set()
    for g in GROUPS:
        lst = sorted(keep[g], key=lambda s: -rank.get(s.get("name", ""), -1))
        for s in lst:
            base = clean(s.get("name", ""))
            nm = f"{ICON[g]} {g}·{base}"
            i = 2
            while nm in used:
                nm = f"{ICON[g]} {g}·{base}{i}"; i += 1
            used.add(nm)
            sites.append(dict(s, name=nm))
    out = {k: v for k, v in d.items() if k != "sites"}
    out["sites"] = sites
    out.pop("logo", None)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    cnt = {g: len(keep[g]) for g in GROUPS}
    print("sites", len(sites), cnt)


if __name__ == "__main__":
    main()
