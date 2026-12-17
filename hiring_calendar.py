#!/usr/bin/env python3
"""채용달력 생성기
공공(공기업/공공기관): 공공데이터포털 '공공기관 채용정보 조회서비스' (ALIO)
사기업: 사람인 OpenAPI
출력(docs/): jobs_corp.ics, jobs_inst.ics, jobs_priv.ics, calendar.html
필요 환경변수: DATA_GO_KR_KEY, SARAMIN_KEY   (pip install requests)
"""
import os, re, json, hashlib, datetime as dt
import requests

# ── 내 조건 ─────────────────────────────────────────
KEYWORDS = ["사무", "행정", "경영", "영업", "해외영업", "국내영업", "영업관리"]
TYPES = ["신입", "인턴", "체험형", "계약직", "무기계약직"]
OUT = "docs"
TODAY = dt.date.today()
CAT = {"corp": "공기업", "inst": "공공기관", "priv": "사기업"}
COLOR = {"corp": "#1a73e8", "inst": "#188038", "priv": "#e8710a"}


def ymd(s):
    d = re.sub(r"\D", "", str(s or ""))[:8]
    return f"{d[:4]}-{d[4:6]}-{d[6:]}" if len(d) == 8 else None


def fetch_public():
    key = os.environ.get("DATA_GO_KR_KEY")
    if not key:
        return []
    # ※ 엔드포인트/필드명은 data.go.kr 활용신청 후 '미리보기'로 한 번 확인하세요.
    r = requests.get(
        "https://apis.data.go.kr/1051000/recruitment/list",
        params={"serviceKey": key, "resultType": "json", "numOfRows": 500,
                "pageNo": 1, "ongoingYn": "Y"},
        timeout=(30, 90))
    rows = r.json().get("result", [])
    return [dict(
        org=x.get("instNm", ""), title=x.get("recrutPbancTtl", ""),
        tags=" ".join(str(x.get(k, "")) for k in
                      ("recrutSeNm", "hireTypeNmLst", "ncsCdNmLst")),
        end=ymd(x.get("pbancEndYmd")),
        url=x.get("srcUrl") or "https://job.alio.go.kr",
        # 기관유형 필드에 '공기업'이 있으면 공기업, 아니면 공공기관
        cat="corp" if "공기업" in str(x.get("instTypeNm", "")) else "inst",
    ) for x in rows]


def fetch_private():
    key = os.environ.get("SARAMIN_KEY")
    if not key:
        return []
    out = []
    for kw in KEYWORDS:
        r = requests.get("https://oapi.saramin.co.kr/job-search",
                         params={"access-key": key, "keywords": kw, "count": 100},
                         headers={"Accept": "application/json"}, timeout=30)
        for j in r.json().get("jobs", {}).get("job", []):
            p = j.get("position", {})
            exp = j.get("expiration-timestamp")
            end = dt.date.fromtimestamp(int(exp)).isoformat() if exp else None
            out.append(dict(
                org=j.get("company", {}).get("detail", {}).get("name", ""),
                title=p.get("title", ""),
                tags=f'{p.get("job-type", {}).get("name", "")} '
                     f'{p.get("experience-level", {}).get("name", "")}',
                end=end, url=j.get("url", ""), cat="priv"))
    return out


def keep(j):
    text = j["title"] + " " + j["tags"]
    return (j["end"] and j["end"] >= TODAY.isoformat()
            and any(k in text for k in KEYWORDS)
            and any(t in text for t in TYPES))


def esc(s):
    return str(s).replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")


def write_ics(cat, jobs):
    L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//hiring-calendar//KO",
         f"X-WR-CALNAME:채용-{CAT[cat]}", "X-WR-TIMEZONE:Asia/Seoul"]
    for j in jobs:
        d = dt.date.fromisoformat(j["end"])
        uid = hashlib.md5((j["org"] + j["title"] + j["end"]).encode()).hexdigest()
        L += ["BEGIN:VEVENT", f"UID:{uid}@hiring",
              f"DTSTAMP:{dt.datetime.utcnow():%Y%m%dT%H%M%SZ}",
              f"DTSTART;VALUE=DATE:{d:%Y%m%d}",
              f"DTEND;VALUE=DATE:{d + dt.timedelta(days=1):%Y%m%d}",
              f"SUMMARY:{esc(f'[{CAT[cat]}] {j['org']} 마감 - {j['title']}')}",
              f"DESCRIPTION:{esc(j['tags'] + chr(10) + j['url'])}",
              f"URL:{j['url']}", f"CATEGORIES:{CAT[cat]}",
              "BEGIN:VALARM", "TRIGGER:-P1D", "ACTION:DISPLAY",
              "DESCRIPTION:채용 마감 D-1", "END:VALARM", "END:VEVENT"]
    L.append("END:VCALENDAR")
    with open(f"{OUT}/jobs_{cat}.ics", "w", encoding="utf-8", newline="") as f:
        f.write("\r\n".join(L))


HTML = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>내 채용달력</title><style>
body{font-family:system-ui,sans-serif;margin:16px;max-width:980px}
.bar{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-bottom:8px}
table{width:100%;border-collapse:collapse;table-layout:fixed}
td,th{border:1px solid #ddd;vertical-align:top;height:90px;padding:2px;font-size:12px}
.n{color:#888}.e{display:block;color:#fff;border-radius:3px;padding:1px 3px;margin:1px 0;
overflow:hidden;white-space:nowrap;text-overflow:ellipsis;text-decoration:none}
</style><div class=bar><button onclick="mv(-1)">◀</button><b id=t></b><button onclick="mv(1)">▶</button>
__LEGEND__</div><table id=c></table><script>
const J=__DATA__,C=__COLORS__,N=__NAMES__;let d=new Date(),on={corp:1,inst:1,priv:1};d.setDate(1);
function mv(x){d.setMonth(d.getMonth()+x);r()}function tg(k,v){on[k]=v;r()}
function r(){const y=d.getFullYear(),m=d.getMonth(),f=d.getDay(),n=new Date(y,m+1,0).getDate();
t.textContent=y+"년 "+(m+1)+"월";let h="<tr>"+"일월화수목금토".split("").map(x=>"<th>"+x).join("")+"</tr><tr>";
for(let i=0;i<f;i++)h+="<td>";for(let i=1;i<=n;i++){const k=y+"-"+String(m+1).padStart(2,0)+"-"+String(i).padStart(2,0);
h+="<td><span class=n>"+i+"</span>"+J.filter(j=>j.end==k&&on[j.cat]).map(j=>
`<a class=e style="background:${C[j.cat]}" href="${j.url}" target=_blank title="${j.title}">[${N[j.cat]}] ${j.org}</a>`).join("");
if((f+i)%7==0&&i<n)h+="<tr>"}c.innerHTML=h}r()</script>"""


def main():
    os.makedirs(OUT, exist_ok=True)
    jobs, seen = [], set()
    for j in fetch_public() + fetch_private():
        key = (j["org"], j["title"], j["end"])
        if key not in seen and keep(j):
            seen.add(key)
            jobs.append(j)
    jobs.sort(key=lambda j: j["end"])
    for cat in CAT:
        write_ics(cat, [j for j in jobs if j["cat"] == cat])
    legend = "".join(
        f'<label style="color:{COLOR[k]}"><input type=checkbox checked '
        f'onchange="tg(\'{k}\',this.checked)"> {v}</label>' for k, v in CAT.items())
    page = (HTML.replace("__LEGEND__", legend)
            .replace("__DATA__", json.dumps(jobs, ensure_ascii=False))
            .replace("__COLORS__", json.dumps(COLOR)).replace("__NAMES__", json.dumps(CAT, ensure_ascii=False)))
    with open(f"{OUT}/calendar.html", "w", encoding="utf-8") as f:
        f.write(page)
    print(f"{len(jobs)}건 생성 → {OUT}/")


if __name__ == "__main__":
    main()
