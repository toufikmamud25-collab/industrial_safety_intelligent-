from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from app.core.security import require_user
from app.simulation.engine import engine
router=APIRouter(prefix="/api",dependencies=[Depends(require_user)])
class Speed(BaseModel): speed:float
class Action(BaseModel): action:str
@router.get('/health')
def health(): return {'success':True,'data':{'status':'healthy'}}
@router.get('/plants')
def plants(): return {'success':True,'data':[{'id':'PLANT-001','name':'Integrated Steel & Chemical Plant'}]}
@router.get('/plants/{plant_id}/live-state')
def live_state(plant_id:str): return {'success':True,'data':engine.state.snapshot()}
@router.get('/zones')
def zones(): return {'success':True,'data':list(engine.state.zones.values())}
@router.get('/sensors/live')
def sensors(): return {'success':True,'data':list(engine.state.sensors.values())}
@router.get('/equipment')
def equipment(): return {'success':True,'data':list(engine.state.equipment.values())}
@router.get('/workers/live')
def workers(): return {'success':True,'data':list(engine.state.workers.values())}
@router.get('/workers/exposed')
def exposed(): return {'success':True,'data':[w for w in engine.state.workers.values() if w['exposed']]}
@router.get('/permits/active')
def permits(): return {'success':True,'data':[p for p in engine.state.permits.values() if p['status']!='INACTIVE']}
@router.get('/risk/live')
def risk(): return {'success':True,'data':{'score':engine.state.plant_risk,'severity':engine.state.severity,'zones':engine.state.zones}}
@router.get('/agents/decisions')
def decisions(): return {'success':True,'data':engine.state.agent_decisions[-20:]}
@router.get('/incidents')
def incidents(): return {'success':True,'data':[] if not engine.state.incident_id else [{'id':engine.state.incident_id,'severity':engine.state.severity,'status':'ACTIVE' if engine.state.emergency_active else 'CLOSED'}]}
@router.post('/simulation/scenario/{name}')
def scenario(name:str):
    allowed={'normal','gas_hot_work','fire','equipment_failure','confined_space','shift_handover'}
    if name not in allowed: raise HTTPException(400,'Unknown scenario')
    engine.set_scenario(name); return {'success':True,'data':engine.state.snapshot()}
@router.post('/simulation/start')
def start(): engine.state.running=True; return {'success':True,'data':{'running':True}}
@router.post('/simulation/pause')
def pause(): engine.state.running=False; return {'success':True,'data':{'running':False}}
@router.post('/simulation/reset')
def reset(): engine.set_scenario('normal'); return {'success':True,'data':engine.state.snapshot()}
@router.post('/simulation/speed')
def speed(body:Speed): engine.state.speed=max(.5,min(10,body.speed)); return {'success':True,'data':{'speed':engine.state.speed}}
@router.post('/emergency/{incident_id}/action')
def emergency_action(incident_id:str,body:Action):
    s=engine.state
    if incident_id!=s.incident_id: raise HTTPException(404,'Incident not found')
    action=body.action
    if action=='acknowledge': s.emergency['acknowledged']=True
    elif action=='suspend_permit': s.permits['PTW-104']['status']='SUSPENDED';s.emergency['permit_suspended']=True
    elif action=='isolate': s.equipment['COKE-OVEN-01']['state']='ISOLATED';s.emergency['equipment_isolated']=True
    elif action=='evacuate': s.emergency['evacuation_started']=True
    elif action=='close': s.emergency_active=False;s.severity='CAUTION'
    for x in s.emergency['actions']:
        mapping={'acknowledge':'ACK','suspend_permit':'SUSPEND','isolate':'STOP','evacuate':'EVAC'}
        if x['id']==mapping.get(action):x['status']='COMPLETED'
    engine.log(f"Emergency action completed: {action}",'HIGH')
    return {'success':True,'data':s.emergency}
@router.post('/rag/query')
def rag_query(payload:dict):
    live=engine.state
    return {'success':True,'data':{'live_facts':[f"Plant risk is {live.plant_risk:.1f} ({live.severity})",f"Scenario: {live.scenario}",f"Incident: {live.incident_id or 'none'}"], 'retrieved_evidence':[{'document':'Demo Plant Hot-Work Procedure','section':'4.2 Gas testing','chunk_id':'demo-hotwork-4.2','score':0.91,'text':'Suspend hot work when flammable gas rises or ventilation becomes ineffective.'}], 'ai_interpretation':'The live conditions indicate an unsafe overlap between gas accumulation, hot work, degraded ventilation and worker presence.' if live.scenario=='gas_hot_work' else 'No compound gas-hot-work emergency is currently established.', 'immediate_actions':['Suspend hot-work permit','Evacuate exposed workers','Isolate ignition sources','Restore ventilation'], 'limitations':'Demo procedure only. No verified regulatory source has been uploaded.'}}
