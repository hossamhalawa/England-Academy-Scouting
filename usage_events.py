"""Optional PostHog events. No browser SDK, persistent identifier or free-text data."""
import json
import secrets
import threading
import urllib.request
from datetime import datetime, timezone

_ALLOWED = {
    'page_viewed': {'page'},
    'academy_viewed': {'academy', 'category', 'squad'},
    'profile_viewed': {'category', 'position_group', 'section'},
    'comparison_viewed': {'players_count', 'phase', 'role'},
    'report_generated': {'report_type'},
    'directory_filtered': {'result_count'},
}


def send(config, session, event, **props):
    if not config or not session or event not in _ALLOWED:
        return
    key, region = config
    if region not in ('eu','us') or not key.startswith('phc_'):
        return
    payload = dict(api_key=key, distinct_id=session, event=event,
                   timestamp=datetime.now(timezone.utc).isoformat(),
                   properties={**{k:v for k,v in props.items() if k in _ALLOWED[event]},
                               '$process_person_profile':False, '$geoip_disable':True})
    def post():
        try:
            req=urllib.request.Request(f'https://{region}.i.posthog.com/i/v0/e/',
                data=json.dumps(payload).encode(), headers={'Content-Type':'application/json'})
            with urllib.request.urlopen(req,timeout=3):
                pass
        except Exception:
            return
    threading.Thread(target=post,daemon=True).start()


def configure(st):
    try:
        key=str(st.secrets['POSTHOG_PROJECT_TOKEN']).strip()
        region=str(st.secrets['POSTHOG_REGION']).lower().strip()
    except (KeyError, FileNotFoundError):
        return None
    if not key.startswith('phc_') or region not in ('eu','us'):
        return None
    with st.expander('Privacy & optional analytics'):
        st.caption('If enabled, PostHog receives page views, academies, position groups, filter result counts, comparison settings and PDF generation with a random session ID. No names, search terms or recordings. Switch off to stop future events.')
        consent=st.checkbox('Share usage for this session',value=False,key='usage_choice')
    if not consent:
        st.session_state.pop('_usage_id',None)
        st.session_state.pop('_usage_last',None)
        return None
    return (key,region), st.session_state.setdefault('_usage_id',secrets.token_hex(16))


def record(st, context, event, marker=None, **props):
    if not context:
        return
    state=st.session_state.setdefault('_usage_last',{})
    value=(marker,props)
    if state.get(event)==value:
        return
    if event=='page_viewed':
        state.clear()
    state[event]=value
    send(*context,event,**props)


def make_report(build, context, kind, *args):
    pdf=build(kind,*args)
    if context:
        send(*context,'report_generated',report_type=kind)
    return pdf
