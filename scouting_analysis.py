"""Shared, testable rules for identity display and scouting calculations."""
from __future__ import annotations

import re
from functools import lru_cache
from datetime import date
import pandas as pd

ALIASES = {
    'longshots': 'Long Shots', 'workrate': 'Work Rate',
    'freekicks': 'Free Kick Taking', 'freekicktaking': 'Free Kick Taking',
    'longthrow': 'Long Throws', 'longthrows': 'Long Throws',
    'penalties': 'Penalty Taking', 'penaltytaking': 'Penalty Taking',
    'onevsone': 'One On Ones', 'oneonone': 'One On Ones', 'oneonones': 'One On Ones',
    'commandofarea': 'Command Of Area', 'offtheball': 'Off The Ball',
    'jumping': 'Jumping Reach', 'jumpingreach': 'Jumping Reach',
    'rushingouttendency': 'Rushing Out', 'punchingtendency': 'Punching',
}

@lru_cache(maxsize=4096)
def attribute_name(value: object) -> str:
    text = re.sub(r'\s+', ' ', str(value if value is not None else '').replace('_',' ')).strip()
    return ALIASES.get(re.sub(r'[^a-z0-9]', '', text.casefold()), text.title())

@lru_cache(maxsize=4096)
def legacy_scale(source: object) -> float | None:
    """Use the importer's declared units, never a player's observed maximum."""
    text = str(source if source is not None else '').casefold()
    # The first importer multiplied 0-20 site ratings by five before writing
    # the legacy attributes table.  The later V51 importer kept 0-20 units.
    if text.startswith('footyshoe fm26'):
        return 100.0
    if 'footyshoe' in text:
        return 20.0
    if any(s in text for s in ('efem', 'fminside', 'sortitoutsi', 'squadcompass', 'footballmanagerblog')):
        # These legacy importers stored public 0–100 scores.
        return 100.0
    return None

@lru_cache(maxsize=256)
def edition_rank(value: object) -> float:
    text = str(value if value is not None else '')
    m = re.search(r'(\d{2,3}(?:\.\d+)?)', text)
    if not m:return -1.0
    return 24.3 if m.group(1) == '243' else float(m.group(1))

def select_attribute_values(raw: pd.DataFrame) -> pd.DataFrame:
    """One known-scale observation per trait; partial profiles can complement it.

    Priority: identity link, breadth of that source profile, edition, explicit
    scale metadata, stable profile key. Never select the largest trait value.
    Every returned row retains the selected source, edition and original units.
    """
    if raw.empty:return raw
    frame = raw.copy()
    frame['attribute'] = frame.attribute.map(attribute_name)
    frame['score'] = pd.to_numeric(frame.score,errors='coerce')
    frame['scale_max'] = pd.to_numeric(frame.scale_max,errors='coerce')
    frame = frame[frame.scale_max.gt(0) & frame.score.ge(0) & frame.score.le(frame.scale_max)]
    frame = frame[~frame.attribute.str.startswith('Unlabeled Slot')].copy()
    frame['normalized_score'] = frame.score * 100.0 / frame.scale_max
    frame['link_rank'] = frame.link_confidence.map({
        'LINKED_USER_PROFILE':3,'EXACT_NAME_AND_CLUB':3,'EXACT_NAME_AND_DOB':3,'VERIFIED_NAME_VARIANT_AND_CLUB':3,'MASTER_ONLY':2,
        'LEGACY_DATABASE':1,'PROVISIONAL_USER_LINK':0}).fillna(1)
    frame['breadth'] = frame.groupby(['canonical_id','profile_key']).attribute.transform('nunique')
    frame['edition_rank'] = frame.fm_edition.map(edition_rank)
    frame = frame.sort_values(['link_rank','breadth','edition_rank','is_workbook','profile_key'],
                              ascending=[False,False,False,False,True],kind='stable')
    return frame.drop_duplicates(['canonical_id','attribute'],keep='first').reset_index(drop=True)

@lru_cache(maxsize=1024)
def position_codes(value: object) -> tuple[set[str],str]:
    text = str(value if value is not None else '').casefold().strip()
    if text in ('','none','nan','<na>'):return set(),'unknown'
    for a,b in {'centre back':'centre-back','center back':'centre-back','center-back':'centre-back',
                'left back':'left-back','right back':'right-back','wing back':'wing-back',
                'centre forward':'centre-forward','center-forward':'centre-forward'}.items():
        text=text.replace(a,b)
    if 'goalkeeper' in text or text=='gk':return {'GK'},'specific'
    codes=set()
    rules={
        'D(C)':r'centre-back|central defender|defender\s*(?:\(centre\)|-\s*(?:right|left)-centre)',
        'D(L/R)':r'left-back|right-back|full[- ]?back|right-sided defender|defender\s*-\s*(?:left|right)(?:$|\s*/)',
        'WB(L/R)':r'wing-back',
        'DM':r'defensive(?:\s*/\s*central)?\s+midfield|holding midfield',
        'M(C)':r'central\s+midfield|midfielder\s*-\s*centre',
        'M(L/R)':r'(?:left|right)\s+midfield|midfielder\s*-\s*(?:left|right)(?:$|\s*/)',
        'AM(C)':r'attacking\s+midfield|second striker',
        'AM(L/R)':r'winger|forward\s*-\s*(?:wide|left|right)',
        'ST':r'centre-forward|striker|forward\s*-\s*centre',
    }
    for code,pattern in rules.items():
        if re.search(pattern,text):codes.add(code)
    if 'central / defensive' in text:codes.update({'M(C)','DM'})
    if 'central / attacking' in text:codes.update({'M(C)','AM(C)'})
    if codes:return codes,'specific' if len(codes)==1 else 'multiple'
    if '/' in text:
        combined=set()
        for part in text.split('/'):
            combined.update(position_codes(part.strip())[0])
        if combined:return combined,'broad'
    if text in ('midfield','midfielder','mf'):return {'M(C)','DM','AM(C)','M(L/R)'},'broad'
    if text in ('defender','df','defence','defense'):return {'D(C)','D(L/R)','WB(L/R)'},'broad'
    if text in ('attack','attacker','at','forward'):return {'ST','AM(L/R)','AM(C)'},'broad'
    return set(),'unknown'

@lru_cache(maxsize=1024)
def primary_lane(value: object) -> str:
    codes,basis=position_codes(value)
    if basis=='broad':
        if '/' in str(value):
            first=primary_lane(str(value).split('/')[0])
            if first:return first
        if 'D(C)' in codes:return 'DEF'
        if 'M(C)' in codes:return 'MID'
        return 'FWD'
    if not codes:return ''
    # Listed primary position, rather than a preference for attacking roles.
    first=re.split(r'\s*/\s*',str(value))[0]
    first_codes,_=position_codes(first)
    choice=first_codes & codes or codes
    priority=('GK','D(C)','WB(L/R)','D(L/R)','DM','M(C)','M(L/R)','AM(C)','AM(L/R)','ST')
    return next((x for x in priority if x in choice),'')

POSITION_FILTERS={
    'Goalkeeper':{'GK'},'Centre-back':{'D(C)'},'Full-back / wing-back':{'D(L/R)','WB(L/R)'},
    'Defensive midfield':{'DM'},'Central midfield':{'M(C)'},'Attacking midfield':{'AM(C)'},
    'Wide midfield / winger':{'M(L/R)','AM(L/R)'},'Striker':{'ST'},
}

def position_group(value: object) -> str:
    lane=primary_lane(value)
    if lane=='GK':return 'Goalkeepers'
    if lane in ('D(C)','D(L/R)','WB(L/R)','DEF'):return 'Defenders'
    if lane in ('M(C)','M(L/R)','DM','AM(C)','MID'):return 'Midfielders'
    if lane in ('AM(L/R)','ST','FWD'):return 'Forwards'
    return 'Position not recorded'

def age_from_dob(dob: object,reference: date | None=None) -> int | None:
    reference=reference or date.today()
    text=str(dob if dob is not None else '').strip()
    # Only exact dates, never a year or cohort proxy.
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}(?:[ T].*)?',text):return None
    try:born=date.fromisoformat(text[:10])
    except ValueError:return None
    years=reference.year-born.year-((reference.month,reference.day)<(born.month,born.day))
    return years if 0<years<100 else None

def season_label(value: object) -> str:
    text=str(value or '').strip()
    m=re.fullmatch(r'(\d{2}|\d{4})/(\d{2}|\d{4})',text)
    if not m:return text
    year=int(m.group(1));year=year+2000 if year<100 else year
    return f'{year}/{str(year+1)[-2:]}'

METRICS={
    'appearance':'appearances','appearances':'appearances','appearances_reported':'appearances',
    'competition_appearances':'appearances','minutes':'minutes','minutes_played':'minutes',
    'goals':'goals','assists':'assists','starts':'starts',
}
def performance_records(base:pd.DataFrame,facts:pd.DataFrame) -> pd.DataFrame:
    """Separate cumulative snapshots from isolated match observations.

    Snapshot repetitions use the largest published cumulative value within the
    same source/context, not their sum. Match details remain available as facts.
    """
    frame=base.copy()
    for col in ['season','club','competition','appearances','starts','minutes','goals','assists']:
        if col not in frame:frame[col]=pd.Series(dtype='object')
    frame['record_scope']='Competition record'
    frame['source_url']=''
    if not facts.empty:
        work=facts.copy()
        work['metric_column']=work.metric.str.casefold().map(METRICS)
        work['value']=pd.to_numeric(work.value,errors='coerce')
        work=work[work.metric_column.notna() & work.value.ge(0)]
        # Single-match evidence, minimum claims, career totals and internationals
        # are shown separately; they must not inflate domestic season totals.
        work=work[~work.record_type.str.contains('single_match|match_start|match_sub|friendly|career_|minimum|international|match_appearance|match_event',case=False,na=False)]
        if not work.empty:
            work['season']=work.season.map(season_label)
            work['club']=work.performance_team.fillna('')
            work['competition']=work.competition.fillna('Context not specified')
            pivot=work.pivot_table(index=['season','club','competition'],columns='metric_column',values='value',aggfunc='max').reset_index()
            pivot['record_scope']='Published snapshot'
            pivot['source_url']=[next(iter(work.loc[(work.season==r.season)&(work.club==r.club)&(work.competition==r.competition),'source_url'].dropna()),'') for _,r in pivot.iterrows()]
            frame=pd.concat([frame,pivot],ignore_index=True,sort=False)
    frame['season']=frame.season.map(season_label)
    for col in ['appearances','starts','minutes','goals','assists']:
        frame[col]=pd.to_numeric(frame[col],errors='coerce')
        frame.loc[frame[col]<0,col]=float('nan')
    # Rows from the same competition can be duplicate imports/snapshots.
    if frame.empty:return frame
    frame['competition']=frame.competition.fillna('Competition not specified')
    frame['club']=frame.club.fillna('')
    return frame.groupby(['season','club','competition','record_scope'],dropna=False,as_index=False).agg(
        {**{k:'max' for k in ['appearances','starts','minutes','goals','assists']},'source_url':'first'})

def season_summary(records:pd.DataFrame) -> pd.DataFrame:
    """Use non-overlapping competition records; otherwise one published context."""
    output=[]
    for season,group in records.groupby('season',dropna=False):
        official=group[group.record_scope=='Competition record']
        chosen=official if not official.empty else group.sort_values(['appearances','minutes'],ascending=False,na_position='last').head(1)
        # Some sources include a total alongside component competitions.
        totals=chosen[chosen.competition.str.contains(r'^(?:total|all competitions|overall)$',case=False,regex=True,na=False)]
        if not totals.empty:chosen=totals.head(1)
        values=chosen[['appearances','starts','minutes','goals','assists']].sum(min_count=1).to_dict()
        output.append({'season':season,**values,'scope':'Recorded competitions' if not official.empty else 'Published context (partial)'})
    return pd.DataFrame(output,columns=['season','appearances','starts','minutes','goals','assists','scope'])

def shared_dimensions(profiles:list[dict],mapping:dict) -> tuple[dict,list[dict]]:
    """Compare identical contributing traits, even when overall coverage differs."""
    shared={axis:[n for n in names if all(n in p for p in profiles)] for axis,names in mapping.items()}
    shared={axis:names for axis,names in shared.items() if names}
    return shared,[{axis:sum(p[n] for n in names)/len(names) for axis,names in shared.items()} for p in profiles]
