"""Local role benchmarks for the assistant."""
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from statistics import median

import streamlit as st
from scouting_analysis import primary_lane,age_from_dob
F={'GK':'Reflexes|Handling|One Vs One|Aerial Reach|Decisions|Positioning','D(C)':'Marking|Tackling|Positioning|Heading|Anticipation|Decisions','D(L/R)':'Tackling|Positioning|Acceleration|Crossing|Stamina|Decisions','DM':'Tackling|Positioning|Anticipation|Passing|Decisions|First Touch','M(C)':'Passing|Vision|Decisions|First Touch|Teamwork|Stamina','AM(C)':'Vision|Passing|Decisions|First Touch|Technique|Off The Ball','AM(L/R)':'Dribbling|Acceleration|Crossing|First Touch|Off The Ball|Decisions','ST':'Finishing|Off The Ball|Composure|First Touch|Anticipation|Acceleration'}
for k,v in [('WB(L/R)','D(L/R)'),('M(L/R)','AM(L/R)'),('DEF','D(C)'),('MID','M(C)'),('FWD','ST')]:F[k]=F[v]


@dataclass
class Player:
    key: str
    name: str
    club: str
    cat: int
    age: int
    position: str
    lane: str
    historical: bool
    data: dict


@st.cache_data(show_spinner=False)
def pool(path, revision):
    scores = {}
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        for key, metric, value in db.execute("""
            SELECT canonical_id, attribute, score FROM attributes
            WHERE source='EFEM FM26' AND score IS NOT NULL
            AND canonical_id NOT IN (SELECT canonical_id FROM excluded_attribute_sources)
        """):
            scores.setdefault(key, {})[metric] = value
        rows = db.execute("""
            SELECT canonical_id,player_name,club,academy_category,dob,age,position,source_scope
            FROM visible_players WHERE academy_category IN ('Category 1','Category 3','Category 4')
        """)
        players = []
        for key, name, club, cat, dob, age, pos, scope in rows:
            age = age_from_dob(dob) or age
            lane = primary_lane(pos)
            if age in (16,17,18) and lane in F:
                players.append(Player(key,name,club,int(cat[-1]),age,pos,lane,
                                      'historical' in (scope or '').lower(),scores.get(key,{})))
        return players


ROLES = {
    'LB':'lb|left backs?|ظهير (?:ايسر|شمال)|اظهرة شمال|اظهرة يسار',
    'RB':'rb|right backs?|ظهير (?:ايمن|يمين)',
    'GK':'gk|keepers?|goalkeepers?|حراس|حارس',
    'D(C)':'cb|cent(?:re|er) backs?|قلب دفاع|قلوب دفاع',
    'D(L/R)':'full ?backs?|اظهرة|ظهير',
    'AM(C)':'cam|attacking midfielders?|صانع العاب|صناع لعب',
    'M(C)':'cm|central midfielders?|وسط ملعب',
    'DM':'dm|cdm|defensive midfielders?|محور',
    'AM(L/R)':'wingers?|lw|rw|جناح|اجنحة',
    'ST':'st|strikers?|مهاجمين|مهاجم',
}
METRICS = {m:m.lower() for v in F.values() for m in v.split('|')}
METRICS.update({'Crossing':'crossing|crosses|عرضيات','Decisions':'decisions?|decision making|قرارات',
                'Passing':'passing|تمرير','Finishing':'finishing|انهاء','Dribbling':'dribbling|مراوغة',
                'Acceleration':'acceleration|تسارع','Vision':'vision|رؤية'})


def norm(s):
    return ' '.join(re.sub(r'[^\w]+',' ',s.lower().translate(
        str.maketrans('٠١٢٣٤٥٦٧٨٩أإآ','0123456789ااا'))).split())


def parse(question, players, previous=None):
    q = norm(question)
    def has(pattern):
        return re.search(r'\b(?:'+pattern+r')\b', q)
    follow = has('only|instead|just|بس|فقط|خليهم|نفس|now|طيب')
    opts = dict(previous) if previous and follow else dict(cats=[3,4],role='',age=None,
                                                          metrics=[],limit=5,keys=[])
    cats = re.findall(r'(?:cat(?:egory)?|كات|فئة) *([134])',q)
    if re.search(r'(?:cat(?:egory)?|كات|فئة) *(?:3 *(?:and|و|or)? *4|4 *(?:and|و|or)? *3)\b',q):
        cats += ['3','4']
    selected = sorted({int(c) for c in cats if c!='1'})
    if selected:
        opts['cats'] = selected
    limit = has(r'(?:top|best|افضل|احسن) *(\d+)')
    if limit:
        opts['limit'] = max(1,min(20,int(limit[1])))
    age = re.search(r'(?<![0-9])(16|17|18)(?![0-9])',q[limit.end():] if limit else q)
    if age:
        opts['age'] = int(age[1])
    role = next((r for r,p in ROLES.items() if has("(?:ال)?(?:"+p+")")),None)
    if role:
        opts.update(role=role,keys=[])
    metrics = [m for m,p in METRICS.items() if has('(?:ال)?(?:'+p+')')]
    if metrics:
        opts['metrics'] = metrics
    keys = [p.key for p in players if p.cat!=1 and norm(p.name) and
            (' '+norm(p.name)+' ' in ' '+q+' ' or
             (p.name=='Nathan Snowball' and has('nathan|snowball|نيثان|ناثان')) or
             (p.name=='Nassim El-Gourja' and has('nassim|نسيم|ونسيم')))]
    if keys:
        opts['keys'] = keys
    if (not any([keys,role,metrics,selected,limit,age]) or
        has('speed|pace|سرعة|السرعة|goals?|assists?|minutes|اهداف|دقائق|u[0-9]+|19|20 سنة|15|21') or
        re.search(r'(?:cat(?:egory)?|كات) *2',q)):
        raise ValueError
    return opts


def rank(players, opts, history=True):
    peers = {}
    candidates = []
    skipped = 0
    for p in players:
        if not history and p.historical:
            continue
        metrics = opts['metrics'] or F[p.lane].split('|')
        if p.cat == 1:
            if all(m in p.data for m in metrics):
                peers.setdefault(p.lane,[]).append(p)
            continue
        if p.cat not in opts['cats'] or (opts['keys'] and p.key not in opts['keys']):
            continue
        if opts['age'] and p.age != opts['age']:
            continue
        role = opts['role']
        if role in ('LB','RB'):
            if ('Left-Back' if role=='LB' else 'Right-Back') not in p.position:
                continue
        elif role and p.lane != role:
            continue
        candidates.append(p)
    results = []
    for p in candidates:
        group = peers.get(p.lane,[])
        metrics = opts['metrics'] or F[p.lane].split('|')
        if len(group)<15 or not all(m in p.data for m in metrics):
            skipped += 1
            continue
        def total(t):
            return sum(t.data[m] for m in metrics)
        score = total(p)
        wins = sum(total(t)<score for t in group)
        exact = [t for t in group if t.position==p.position and t.age==p.age]
        edges = {m:p.data[m]-median(t.data[m] for t in group) for m in metrics}
        order = sorted(edges,key=edges.get,reverse=True)
        results.append((wins/len(group),p,wins,len(group),sum(total(t)<score for t in exact),
                        len(exact),[m for m in order if edges[m]>0][:2],
                        [m for m in reversed(order) if edges[m]<0][:1]))
    return sorted(results,key=lambda r:(-r[0],r[1].name)),skipped


def speed_reply(path, catalog, q, ar, visual=None):
    import pandas as pd
    if re.search(r"km|mph|كيلو|كم س|top speed|مسجل",q):
        return "مفيش قياسات سرعة فعلية متاحة." if ar else "No measured sprint speeds are available."
    cats = re.findall(r"(?:كات(?:يجوري)?|الفئة|فئة|cat(?:egory)?)\s*([1-4])\b",q)
    if not cats:
        for i,word in enumerate(("الاولي|الاولى","الثانية|التانية","الثالثة|التالتة","الرابعة"),1):
            if re.search(word,q):
                cats.append(str(i))
                q = re.sub("الفئة (?:"+word+")","كات "+str(i),q)
    rest = re.sub(r"(?:كات(?:يجوري)?|الفئة|فئة|cat(?:egory)?)\s*[1-4]\b"," ",q)
    rest = re.sub(r"\b(?:مين|هو|اسرع|بالسرعة|سرعة|السرعة|لاعب|لاعيب|لعيب|لاعبين|في|ف|من|علي|مستوي|البيانات|قاعدة|الداتا|كلها|who|is|the|fastest|players?|in|pace|with|highest|best|database|top|ع|عندنا|عنده|اعلى|اعلي|and|what|about|طب|طيب|و|بس|only)\b"," ",rest)
    if rest.strip() or len(cats)>1:
        return "حدّد فئة واحدة أو اسأل عن أسرع لاعب في القاعدة كلها." if ar else "Ask for the fastest player overall or in one category."
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        players = pd.read_sql_query("SELECT canonical_id,player_name,club,academy_category,source_scope FROM visible_players",db)
    if cats:
        players = players[players.academy_category.eq("Category "+cats[0])]
    frame = catalog()
    pace = frame.loc[frame.attribute.eq("Pace"),["canonical_id","normalized_score"]].dropna()
    valid = players.merge(pace.drop_duplicates("canonical_id"),on="canonical_id")
    if valid.empty:
        return "مفيش بيانات سرعة كافية." if ar else "No comparable pace data."
    winners = valid[valid.normalized_score.eq(valid.normalized_score.max())]
    if visual is not None:
        top=valid.nlargest(max(5,len(winners)),"normalized_score").copy()
        top["historical"]=top.source_scope.str.contains("historical",case=False,na=False)
        visual.append(top.rename(columns={"normalized_score":"skill_Pace"}))
    names = []
    for p in winners.itertuples():
        old = "historical" in str(p.source_scope).lower()
        label = (" (سجل تاريخي)" if ar else " (historical)") if old else ""
        names.append(f"**{p.player_name}** · {p.club}{label}")
    scope = "Cat "+cats[0] if cats else ("كل الفئات" if ar else "all categories")
    intro = f"أعلى مؤشر سرعة في {scope}" if ar else f"Highest pace indicator in {scope}"
    note = (f"بيانات السرعة متاحة لـ {len(valid)} من أصل {len(players)}. ده مؤشر للمقارنة، مش سرعة مقاسة بالكيلومتر في الساعة."
            if ar else f"Pace is available for {len(valid)} of {len(players)}. This is a rating, not measured sprint speed.")
    return intro+"\n\n" + "  \n".join(names)+"\n\n"+note


def _respond(query, turns, path, catalog):
    import os
    import pandas as pd
    from datetime import date
    from scout_questions import gemini_key, offline, execute, format_result
    ar = bool(re.search("[ء-ي]",query))
    q = norm(query)
    if turns and re.fullmatch(r"(?:طب |طيب )?(?:الحاليين|حاليين|current)(?: بس| فقط| only)?",q):
        from scout_metrics import skill_shortlist
        if skill_shortlist(norm(turns[-1][0]),F):
            query=turns[-1][0]+" "+("الحاليين بس" if ar else "current only")
            q=norm(query)
    speed = r"اسرع|سرع[هة]|fastest|speed|\bpace\b|sprint"
    if turns and re.fullmatch(r"(?:طب |طيب |what about )?(?:كات|cat) *[1-4]",q) and (
        turns[-1][1][0].startswith(("أعلى مؤشر سرعة","Highest pace indicator"))):
        q = "fastest "+q
    if re.search(speed,q):
        visual=[]
        msg = speed_reply(path,catalog,q,ar,visual)
        if not msg.startswith(("حدّد", "Ask for")) and not re.search(r"مؤشر|ميتريك|metric|index|%|وزن|score|صمم|اعمل",query,re.I):
            return (msg,visual[0],dict(title=msg.splitlines()[0])) if visual else (msg,None)
    if not re.search("مؤشر|ميتريك|metric|index|%|وزن|score|صمم",query,re.I) and (re.search(r"(?:cat(?:egory)?|كات) *[34]",q) and
        re.search(r"(?:cat(?:egory)?|كات) *1",q) and re.search(r"vs|against|مقارنة|مقابل|peers",q)):
        players = pool(path.resolve(),(path.stat().st_mtime_ns,date.today()))
        opts = parse(query,players)
        rows,_ = rank(players,opts)
        title = "عدد أقران نفس المركز في الفئة الأولى اللي تفوّق عليهم اللاعب، سن 16–18" if ar else "Cat 1 peers outperformed in the same role, ages 16–18"
        if not rows:
            return ("مفيش عينة كافية." if ar else "Insufficient peers."),None
        chart=pd.DataFrame([dict(player_name=p.name,club=p.club,historical=p.historical,
                                  skill_Peers=share*100) for share,p,*_ in rows[:opts["limit"]]])
        return "",chart,dict(title="مقارنة بأقران الفئة الأولى" if ar else "Category 1 benchmark")
    from scout_aggregate import aggregate
    sql = None if re.search(r"مؤشر|صمم|ابتكر|وزن|%|٪|metric|index",query,re.I) else (aggregate(q) or offline(q))
    if not sql:
        # Hosted deployments must opt in with a server-side key.
        hosted = bool(os.getenv("GEMINI_API_KEY"))
        if not hosted:
            try:
                hosted = bool(st.secrets.get("GEMINI_API_KEY"))
            except (FileNotFoundError,KeyError):
                pass
        local = st.get_option("server.address")=="127.0.0.1"
        cloud = "gemini" if (hosted or local) and gemini_key() else False
        from scout_metrics import role_shortlist
        if not cloud and not os.getenv("SCOUT_OLLAMA_MODEL") and not role_shortlist(q,F):
            return (("الأسئلة المفتوحة مش متصلة بالنموذج حاليًا. تقدر تسأل عن الترتيب أو إحصائيات الموسم." if ar else
                    "Open questions are offline. Rankings and season totals are available."),None)
        from scout_metrics import analyse
        reply,plan = analyse(query,turns,path,catalog,F,cloud,ar)
        return (*reply,plan)
    cols,rows=execute(path,True,F,sql)
    if not rows:
        return format_result(cols,rows,ar)
    df=pd.DataFrame(rows,columns=cols)
    if "role_rank" in df:
        from scout_metrics import attach_skills
        lane=primary_lane(df.iloc[0].position)
        df=attach_skills(df,catalog(),F[lane].split("|"))
    return "",df,dict(title="")


def respond(query, turns, path, catalog):
    return _respond(query, turns, path, catalog)[:2]


def render(path, catalog):
    from scout_visuals import show
    turns = st.session_state.setdefault("scout_chat",[])
    for i,(question,result,*extra) in enumerate(turns):
        with st.chat_message("user"):
            st.text(question)
        with st.chat_message("assistant"):
            show(question,result,dict((extra[0] if extra else None) or {},turn=i))
    query = st.chat_input("Ask about any player, club or season…",max_chars=1600)
    if not query or not query.strip():
        return
    query = query.strip()
    with st.chat_message("user"):
        st.text(query)
    with st.chat_message("assistant"):
        plan = None
        try:
            with st.spinner("Checking the database…"):
                response = _respond(query,turns,path,catalog)
                result = response[:2]
                plan = response[2] if len(response)>2 else None
        except (ValueError,sqlite3.Error,KeyError,TypeError,IndexError,AttributeError):
            result = ("تعذّر تنفيذ البحث بالشكل ده. جرّب تحدد المركز أو المقياس المطلوب." if re.search("[ء-ي]",query) else "I couldn't verify this from the available data."),None
        except OSError as exc:
            if getattr(exc,"code",0) in (400,401,403):
                result = ("خدمة الأسئلة المفتوحة رفضت الطلب. راجع إعدادات الربط." if re.search("[ء-ي]",query) else "Model request rejected. Check the service configuration."),None
            elif getattr(exc,"code",0)==429:
                result = "وصلنا لحد طلبات النموذج. البحث المحلي لسه متاح." if re.search("[ء-ي]",query) else "Model rate limit reached. Local searches still work.",None
            else:
                result = "Connection unavailable. Please try again.",None
        show(query,result,dict(plan or {},turn=len(turns)))
        turns.append((query,result,plan))
        del turns[:-30]
