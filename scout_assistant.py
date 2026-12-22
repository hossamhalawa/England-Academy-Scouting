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

def render(path, navigate):
    import os
    from datetime import date
    players = pool(path.resolve(),(path.stat().st_mtime_ns,date.today()))
    options = ["Top 5 Cat 3 & 4 vs Cat 1","Nathan Snowball & Nassim El-Gourja","Top 5 Cat 4 vs Cat 1"]
    prompt = None
    for col,label in zip(st.columns(3),options):
        if col.button(label,width="stretch"):
            prompt = label
    history = st.checkbox("Include historical records",value=True,key="assistant_history")
    state = st.session_state
    from scout_questions import offline, model_sql, answer, gemini_key
    cloud = False
    if gemini_key() and st.get_option("server.address")=="127.0.0.1":
        if st.checkbox("Gemini · sends schema and up to three questions, no result rows",value=True):
            cloud = "gemini"
    elif os.getenv("SCOUT_OPENAI_MODEL") and os.getenv("OPENAI_API_KEY"):
        cloud = st.checkbox("Use OpenAI for open questions · sends schema and up to three questions, no result rows")
    model = cloud or bool(os.getenv("SCOUT_OLLAMA_MODEL"))
    st.caption("Open questions enabled" if model else "Local search · role rankings, player count, top scorers and Cat 1 comparisons. Open-ended AI is offline.")
    question = st.chat_input("Ask about the database · عايز أفضل لاعب وسط مدافع",max_chars=400)
    if question or prompt or "assistant_query" not in state:
        query = question or prompt or options[0]
        q = norm(query)
        state.assistant_query = query
        state.assistant_error = False
        state.assistant_sql = None
        previous = state.get("scout_questions",[])
        try:
            sql = offline(q)
            comparison = prompt or re.search(r"\b(vs|against|مقارنة|مقارنه|مقابل|peers)\b",q) or q in (
                "نيثان ونسيم","ناثان ونسيم","nathan snowball nassim el gourja","cat 4 only","cat 3 only")
            if not sql and model and not comparison:
                sql = model_sql(query,previous,cloud)
            if sql:
                state.assistant_sql = sql
            elif comparison or re.search(r"(cat|كات|نيثان|نسيم|nathan|nassim)",q) or (
                    state.get("assistant_opts") and re.search(r"only|بس|فقط",q)):
                if re.search(r"\b(كام|عدد|how many|count|transfers|انتقالات)\b",q):
                    raise ValueError
                state.assistant_opts = parse(query,players,state.get("assistant_opts"))
            else:
                raise ValueError
            state.scout_questions = (previous+[query])[-2:] if question else []
        except OSError as error:
            state.assistant_error = True
            st.warning(f"Model unavailable ({getattr(error, 'code', 'network')}). Local searches still work.")
            return
        except (ValueError,KeyError,TypeError,IndexError,AttributeError):
            state.assistant_error = True
    if state.get("assistant_error"):
        st.warning("مش قادر أجاوب على الصيغة دي بدقة. جرّب «أفضل لاعب وسط مدافع» أو «كام لاعب عندنا؟». الأسئلة المفتوحة محتاجة نموذج متصل.")
        return
    if state.get("assistant_sql"):
        st.text(state.assistant_query)
        answer(st,path,F,state.assistant_sql,history,bool(re.search("[ء-ي]",state.assistant_query)))
        return
    o = state.assistant_opts
    st.text(state.assistant_query)
    results, skipped = rank(players,o,history)
    scope = "Cat " + " + ".join(map(str,o["cats"]))
    basis = " + ".join(o["metrics"]) or "Six equal-weight indicators per role"
    st.caption(f"{scope} · {o['role'] or 'All roles'} · Age {o['age'] or '16–18'} · {basis} · {len(results)} eligible · {skipped} insufficient data or peers")
    st.markdown("**Share of Cat 1 peers outperformed** · Same role group, ages 16–18. Ties excluded from wins.")
    with st.expander("How to read this shortlist"):
        st.write("A screening signal for video review. Each player needs complete indicators and at least 15 eligible Cat 1 peers. Age filters narrow candidates only. Historical records may reflect previous squads. Strengths and gaps compare with the group median.")
        for lane in sorted({r[1].lane for r in results[:o['limit']]}):
            st.caption(lane+" · "+", ".join(o["metrics"] or F[lane].split("|")))
    if not results:
        st.info("No player matches these filters. Try another position or age." if not skipped else
                "Matching players lack complete data or 15 eligible Cat 1 peers. Try another role or include historical records.")
    for share,p,w,n,ew,en,high,low in results[:o["limit"]]:
        with st.container(border=True):
            left,right = st.columns([3,1])
            left.markdown(f"**{p.name}** · {p.club}")
            left.caption(f"Cat {p.cat} · {p.age} · {p.position}" + (" · Historical" if p.historical else ""))
            right.button("Player profile",key="scout_"+p.key,on_click=navigate,
                         args=("Player Profile",p.club,p.key),width="stretch")
            st.progress(share,text=f"{w} of {n} Cat 1 peers · {share:.1%} · {p.lane}")
            if high or low:
                st.write("   ·   ".join(s for s in [
                    "Above median — "+", ".join(high) if high else "",
                    "Review — "+low[0] if low else ""] if s))
            st.caption("Same age & exact position · "+(f"{ew} of {en}" if en>=15 else f"Only {en} peers — insufficient sample"))
