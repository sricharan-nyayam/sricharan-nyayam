#!/usr/bin/env python3
"""Generate self-hosted GitHub profile cards as SVG."""
import html, json, os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "profile/config.json").read_text())
OUT = ROOT / "profile-cards"
OUT.mkdir(exist_ok=True)
TOKEN = os.environ["GITHUB_TOKEN"]
RED, BG, PANEL, BORDER, WHITE, MUTED = "#f05252", "#0b0d12", "#111720", "#26303d", "#f3f4f6", "#9ca3af"

def esc(v): return html.escape(str(v), quote=True)
def t(x,y,s,size=14,color=WHITE,weight=500):
    return f'<text x="{x}" y="{y}" fill="{color}" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="{size}" font-weight="{weight}">{esc(s)}</text>'
def start(w,h,label):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">',f'<rect width="{w}" height="{h}" rx="18" fill="{BG}"/><rect x="1" y="1" width="{w-2}" height="{h-2}" rx="17" fill="none" stroke="{BORDER}"/>']
def save(name,parts):
    parts.append("</svg>")
    (OUT/name).write_text("\n".join(parts)+"\n",encoding="utf-8")
def main():
    now=datetime.now(timezone.utc)
    start_date=(now-timedelta(days=364)).replace(hour=0,minute=0,second=0,microsecond=0)
    query="""query($login:String!,$from:DateTime!,$to:DateTime!){
      user(login:$login){
        followers{totalCount}
        repositories(ownerAffiliations:OWNER,privacy:PUBLIC,first:100,isFork:false){
          totalCount nodes{name stargazerCount languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}
        }
        contributionsCollection(from:$from,to:$to){
          contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}
        }
      }
    }"""
    payload=json.dumps({"query":query,"variables":{"login":CFG["username"],"from":start_date.isoformat().replace("+00:00","Z"),"to":now.isoformat().replace("+00:00","Z")}}).encode()
    req=Request("https://api.github.com/graphql",data=payload,headers={"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json","User-Agent":"github-profile-cards"})
    with urlopen(req,timeout=30) as response: data=json.loads(response.read())
    if data.get("errors"): raise RuntimeError(data["errors"])
    user=data["data"]["user"]
    if not user: raise RuntimeError("GitHub user not found")
    repos=user["repositories"]["nodes"]
    calendar=user["contributionsCollection"]["contributionCalendar"]
    stars=sum(r["stargazerCount"] for r in repos)
    stats=[("PUBLIC REPOSITORIES",len(repos)),("STARS EARNED",stars),("FOLLOWERS",user["followers"]["totalCount"]),("CONTRIBUTIONS / 365D",calendar["totalContributions"])]
    p=start(920,220,"GitHub profile overview")
    p += [t(34,43,"GITHUB / PROFILE OVERVIEW",13,RED,700),t(34,82,CFG["display_name"],27,WHITE,700),t(34,110,CFG["headline"],14,MUTED)]
    for i,(label,value) in enumerate(stats):
        x=34+i*220
        p += [f'<rect x="{x}" y="132" width="202" height="62" rx="10" fill="{PANEL}" stroke="{BORDER}"/>',t(x+14,155,label,10,MUTED,600),t(x+14,183,value,23,WHITE,700)]
    p.append(t(34,210,"PUBLIC REPOSITORY METRICS  ·  UPDATED "+now.strftime("%d %b %Y UTC"),9,MUTED))
    save("overview.svg",p)
    langs,colors={},{}
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            name=edge["node"]["name"]; langs[name]=langs.get(name,0)+edge["size"]; colors[name]=edge["node"].get("color") or RED
    top=sorted(langs.items(),key=lambda x:x[1],reverse=True)[:7]; total=sum(langs.values()) or 1
    p=start(920,255,"Programming languages in public repositories")
    p += [t(34,43,"LANGUAGES / PUBLIC REPOSITORIES",13,RED,700),t(34,73,"A size-weighted view of code across my public repositories",13,MUTED)]
    for i,(name,count) in enumerate(top):
        y=108+i*20; pct=count/total
        p += [t(34,y,name,12,WHITE,600),f'<rect x="190" y="{y-11}" width="600" height="9" rx="4" fill="{PANEL}"/>',f'<rect x="190" y="{y-11}" width="{max(2,600*pct):.1f}" height="9" rx="4" fill="{esc(colors.get(name,RED))}"/>',t(815,y,f"{pct*100:.1f}%",11,MUTED)]
    if not top: p.append(t(34,125,"No public language data available yet.",14,MUTED))
    p.append(t(34,238,"Calculated from GitHub language byte counts · forks excluded",9,MUTED))
    save("languages.svg",p)
    days=[d for week in calendar["weeks"] for d in week["contributionDays"]]
    p=start(920,205,"GitHub contribution activity over the last 365 days")
    p += [t(34,43,"CONTRIBUTION ACTIVITY / LAST 365 DAYS",13,RED,700),t(34,72,f'{calendar["totalContributions"]:,} contributions in the selected period',14,WHITE,600)]
    for i,d in enumerate(days):
        col,row=divmod(i,7); n=d["contributionCount"]
        color="#202833" if n==0 else "#6f252c" if n<=2 else "#a8323b" if n<=5 else "#d4434b" if n<=9 else RED
        p.append(f'<rect x="{34+col*14}" y="{96+row*14}" width="10" height="10" rx="2" fill="{color}"><title>{esc(d["date"])}: {n} contributions</title></rect>')
    p += [t(34,190,"Daily contribution calendar · GitHub account data",10,MUTED),t(720,190,"Updated "+now.strftime("%d %b %Y"),10,MUTED)]
    save("activity.svg",p)
    projects=CFG.get("featured_projects",[])
    p=start(920,260,"Featured projects")
    p += [t(34,43,"SELECTED WORK / PROJECTS",13,RED,700),t(34,72,"A few things I have built or contributed to",14,MUTED)]
    for i,project in enumerate(projects[:3]):
        y=96+i*52
        p += [f'<rect x="28" y="{y-18}" width="864" height="44" rx="9" fill="{PANEL}" stroke="{BORDER}"/>',f'<rect x="28" y="{y-18}" width="4" height="44" rx="2" fill="{RED}"/>',t(46,y,project["name"],14,WHITE,700),t(46,y+17,project["subtitle"],10,RED,600),t(430,y+2,project["description"][:78],10,MUTED)]
    p.append(t(34,244,"Project status and limitations are documented in each repository.",9,MUTED))
    save("projects.svg",p)
if __name__=="__main__": main()
