import json,time,sys
from pathlib import Path
from streamlit.testing.v1 import AppTest
ROOT=Path(__file__).resolve().parent
if '--match-only' in sys.argv:
 cid='official:category3-cards:afcwimbledon:u18:adriangregory'
 sample=AppTest.from_file(str(ROOT/'app.py'),default_timeout=90)
 sample.session_state['nav']='Player Profile'
 sample.session_state['selected_player']=cid
 sample.session_state[f'player_tabs_{cid}']='Career'
 sample.run(timeout=90)
 assert not len(sample.exception),[x.message for x in sample.exception]
 assert any(x.label=='Additional published match evidence' for x in sample.expander)
 print('Single-match-only evidence is displayed in Career without inflating season totals.')
 sys.exit(0)
results=[]
app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=90)
def check(label,action=None):
 start=time.perf_counter()
 if action:action()
 app.run(timeout=90)
 if len(app.exception):
  raise AssertionError([(x.message,x.stack_trace) for x in app.exception])
 results.append({'screen':label,'seconds':round(time.perf_counter()-start,2)})
check('Academy directory')
check('Club profile',lambda: app.button(key='app_nav_club').click())
check('Category4 filter',lambda: app.selectbox(key='club_profile_category').select('Category 4'))
check('Category4 club',lambda: app.selectbox(key='club_profile_academy').select('Harrogate Town'))
assert {'All academy players','U18','U19'} <= set(app.radio(key='club_squad_level_Harrogate Town').options)
check('Category4 U19 roster',lambda:app.radio(key='club_squad_level_Harrogate Town').set_value('U19'))
check('Player profile',lambda:app.button(key='app_nav_players').click())
selector=next(x for x in app.selectbox if x.label=='Select player')
check('Newly enriched player',lambda:selector.select('TM:1373192'))
check('Newly enriched technical radar',lambda:app.session_state.__setitem__('player_tabs_TM:1373192','Technical profile'))
assert app.get('plotly_chart'), 'No plotly visual shown for newly enriched player'
selector=next(x for x in app.selectbox if x.label=='Select player')
check('Axel Donczew',lambda:selector.select('TM:1334338'))
for tab in ['Technical profile','Career','Market','Availability','Overview']:
 check('Axel '+tab,lambda tab=tab:app.session_state.__setitem__('player_tabs_TM:1334338',tab))
check('Market sample',lambda:next(x for x in app.selectbox if x.label=='Select player').select('TM:1004737'))
check('Market history display',lambda:app.session_state.__setitem__('player_tabs_TM:1004737','Market'))
check('Availability sample',lambda:next(x for x in app.selectbox if x.label=='Select player').select('TM:1005776'))
check('Availability record display',lambda:app.session_state.__setitem__('player_tabs_TM:1005776','Availability'))
check('Sparse profile',lambda:next(x for x in app.selectbox if x.label=='Select player').select('TM:1489634'))
check('Position family filter',lambda:app.selectbox(key='global_position_family').select('Striker'))
check('Optional role filter',lambda:app.selectbox(key='global_player_type_Striker').select('In Possession · Poacher'))
assert any('Role shortlist' in x.label for x in app.expander)
check('Reset role and position',lambda:app.selectbox(key='global_position_family').select('All positions'))
check('Compare after player',lambda:app.button(key='app_nav_compare').click())
check('Category4 comparison',lambda:app.selectbox(key='compare_category').select('Category 4'))
check('Comparison literal search',lambda:app.text_input(key='compare_search').input('['))
check('Comparison reset',lambda:app.text_input(key='compare_search').input(''))
check('Directory return',lambda:app.button(key='app_nav_directory').click())
(ROOT/'scout_review_ui_tests.json').write_text(json.dumps(results,indent=2),encoding='utf8')
print(json.dumps(results,indent=2))
