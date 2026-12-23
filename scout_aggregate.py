"""Common aggregate questions on the same snapshot used by the profile."""
import re
from scout_questions import LANES


def aggregate(q):
    total=re.search(r"\b(?:كم عدد|كم|كام|عدد|how many|count)\b",q)
    if total and re.search(r"لاعب|لعيب|لاعيب|players?",q):
        group=re.search(r"(?:كل|لكل|per|each|by) (?:فئة|فئه|كاتيجوري|category|club|academy|نادي|اكاديمية)",q)
        if group:
            key="academy_category" if re.search(r"فئة|فئه|كاتيجوري|category",group[0]) else "club"
            q=q.replace(group[0]," ")
    else:
        total=group=None
    cat=re.search(r"\b(?:كات(?:يجوري)?|الفئة|cat(?:egory)?)\s*([1-4])\b",q)
    where=[]
    if cat:
        where.append(f"p.academy_category='Category {cat[1]}'")
        q=q.replace(cat[0]," ")
    current=re.search(r"\b(?:الحاليين|حاليين|current)\b",q)
    if current:
        q=q.replace(current[0]," ")
        where.append("p.historical=0")
    under=re.search(r"\b(?:تحت|under|u) *(1[4-9]|2[0-3])\b",q)
    if under:
        where.append(f"p.age<{int(under[1])}")
        q=q.replace(under[0]," ")
    for lane,patt in LANES.items():
        m=re.search(r"\b(?:ال)?(?:"+patt+r")\b",q)
        if m:
            q=q.replace(m[0]," ")
            where.append(f"p.lane='{lane}'")
            break
    def filters():
        return " WHERE "+" AND ".join(where) if where else ""
    fillers=r"\b(?:the|of|in|are|there|at|for|by|players?|عندنا|عندي|فيه|في|ف|من|بس|فقط|only|لاعبين|اللاعبين|لاعب|لاعيب|لعيب|موجودين|اكاديمية|الاكاديمية|الداتا|القاعدة|قاعدة|البيانات|مين|هو|عايز|عاوز|هات|طلعلي|الاكثر|اكتر|اكثر|highest|most|who|has|with)\b"
    if total:
        q=q.replace(total[0]," ")
        if re.sub(fillers," ",q).strip():
            return None
        if group:
            return f"SELECT p.{key},COUNT(*) AS players FROM players p"+filters()+f" GROUP BY p.{key} ORDER BY players DESC"
        return "SELECT COUNT(*) AS players FROM players p"+filters()
    season=re.search(r"\b(?:20)?(2[0-6]) (?:20)?(2[1-7])\b",q)
    if season and int(season[2])==int(season[1])+1:
        where.append(f"s.season='{season[1]}/{season[2]}'")
        q=q.replace(season[0]," ")
    minimum=re.search(r"(?:بحد ادني|بحد ادنى|على الاقل|at least|minimum) (\d{1,5}) (?:دقيقة|دقيقه|minutes)",q)
    if minimum:
        q=q.replace(minimum[0]," ")
    per90=re.search(r"(?:لكل|كل|per) (?:90|تسعين)(?: دقيقة| minutes)?",q)
    if per90:
        q=q.replace(per90[0]," ")
    top=re.search(r"\b(?:افضل|اقوى|احسن|top|best) *(\d{1,2})?\b",q)
    limit=min(50,int(top[1])) if top and top[1] else 5
    if top:
        q=q.replace(top[0]," ")
    metrics={
        "goals":"اهداف|هدافين|هداف|سجل|goals?|scorers?",
        "assists":"اسيستات|اسيست|تمريرات حاسمة|صناعة الاهداف|assists?",
        "minutes":"دقائق|دقيقة|minutes",
        "appearances":"مشاركات|مباريات|appearances",
        "starts":"مشاركات اساسية|starts",
        "contributions":"مساهمات تهديفية|مساهمة تهديفية|مساهمات|goal contributions",
    }
    for metric,patt in metrics.items():
        match=re.search(r"\b(?:ال)?(?:"+patt+r")\b",q)
        if match:
            q=q.replace(match[0]," ")
            break
    else:
        return None
    if season:
        q=q.replace("موسم"," ").replace("season"," ")
    if re.sub(fillers," ",q).strip() or (per90 and metric in ("minutes","starts","appearances")):
        return None
    expr="SUM(s.goals+s.assists)" if metric=="contributions" else f"SUM(s.{metric})"
    if per90:
        expr=f"90.0*{expr}/NULLIF(SUM(s.minutes),0)"
        metric+="_per_90"
    having=f" HAVING SUM(s.minutes)>={int(minimum[1])}" if minimum else " HAVING SUM(s.appearances)>0"
    return (f"SELECT p.player_name,p.club,p.historical,ROUND({expr},3) AS {metric} "
            "FROM players p JOIN performances s USING(canonical_id)"+filters()+
            " GROUP BY p.canonical_id"+having+f" AND {expr} IS NOT NULL ORDER BY {expr} DESC,p.player_name LIMIT {limit}")
