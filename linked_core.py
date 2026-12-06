"""Linked syringe plans and injection reconciliation. Research planning only."""
from copy import deepcopy
from math import isfinite
from nucmed_core import number, timestamp, minutes, at, dose_plan
from injection_core import resolve_time

SCHEMA='nucmed-linked-syringes-v1'

def optional(x,name,positive=False):
    return None if x is None or x=='' else number(x,name,positive=positive,nonnegative=not positive)

def target_activity(mode, value, weight=None, volume=None):
    x=number(value,'user-entered target',positive=True)
    if mode=='MBq/kg': return x*number(weight,'mouse weight (g)',positive=True)/1000
    if mode=='MBq/mL': return x*number(volume,'filled volume (uL)',positive=True)/1000
    if mode=='MBq': return x
    raise ValueError('Unknown target mode')

def make_plan(meta, syringe_id, subject_id, prep_time, planned_time, target, volume, weight=None, group=None, loss=0, study_id='Study', mode='MBq', molar=None, mw=None, molar_time=None, scan_start=None, scan_end=None):
    sid=str(syringe_id).strip() if syringe_id is not None else ''; subject=str(subject_id).strip() if subject_id is not None else ''
    if not sid or not subject or sid.lower()=='nan' or subject.lower()=='nan' or not str(study_id).strip() or not str(meta.get('batch_id','')).strip(): raise ValueError('Syringe, mouse/session, batch and study IDs are required')
    ref=meta['stock_assay_time']; h=number(meta['half_life_min'],'half-life',positive=True)
    prep=resolve_time(prep_time,ref); inj=resolve_time(planned_time,ref)
    # The scan interval is frozen with the preparation; optional for older/manual plans.
    if bool(scan_start)!=bool(scan_end): raise ValueError('Supply both planned scan start and end')
    scan_start=resolve_time(scan_start,inj) if scan_start else None
    scan_end=resolve_time(scan_end,inj) if scan_end else None
    if scan_start and (minutes(inj,scan_start)<0 or minutes(scan_start,scan_end)<=0): raise ValueError('Invalid planned scan interval')
    weight=optional(weight,'weight',True); molar=optional(molar,'molar activity',True); mw=optional(mw,'molecular weight',True)
    mbq=target_activity(mode,target,weight,volume)
    p=dose_plan(meta['stock_MBq'],meta['stock_mL'],h,minutes(ref,prep),minutes(ref,inj),mbq,volume,meta['minimum_draw_uL'],loss)
    if p['issues']: raise ValueError(p['issues'])
    if p['stock_consumed_uL']>meta['stock_mL']*1000-meta['reserve_uL']+1e-8: raise ValueError('Insufficient usable stock')
    mtime=resolve_time(molar_time or ref,ref) if molar is not None else None
    nmol=at(p['prep_MBq'],prep,mtime,h)/molar if molar is not None else None
    mass=nmol*mw/1000 if nmol is not None and mw is not None else None
    snapshot={k:deepcopy(meta[k]) for k in ('radionuclide','half_life_min','tracer','batch_id','operator','stock_assay_time','stock_MBq','stock_mL','reserve_uL','minimum_draw_uL','buffer') if k in meta}
    return {**snapshot,**p,'syringe_id':sid,'subject_id':subject,'study_id':str(study_id).strip(),'prep_time':prep,'planned_injection_time':inj,'planned_MBq':mbq,'planned_volume_uL':float(volume),'planned_body_mass_g':weight,'scan_group':group,'planned_scan_start_time':scan_start,'planned_scan_end_time':scan_end,'scan_delay_min':minutes(inj,scan_start) if scan_start else None,'scan_duration_min':minutes(scan_start,scan_end) if scan_start else None,'target_mode':mode,'target_value':float(target),'extra_loss_uL':float(loss),'molar_activity_GBq_umol':molar,'molar_activity_reference_time':mtime,'molecular_weight_g_mol':mw,'planned_tracer_nmol':nmol,'planned_tracer_mass_ug':mass,'planned_specific_activity_MBq_ug':molar*1000/mw if molar is not None and mw is not None else None}

def empty_measurements():
    return {'pre_MBq':None,'pre_time':'','injection_time':'','residual_MBq':None,'residual_time':'','actual_body_mass_g':None,'actual_volume_uL':None,'injection_notes':'','injection_operator':'','calibrator_id':''}

def new_project(): return {'schema':SCHEMA,'records':{}}

def add_plans(project,plans):
    result=deepcopy(project)
    for p in plans:
        sid=p['syringe_id']
        if sid in result['records']: raise ValueError(f'Syringe ID {sid} already exists; use a unique ID. Existing records were not changed.')
        if any(r['plan']['study_id']==p['study_id'] and r['plan']['subject_id']==p['subject_id'] for r in result['records'].values()): raise ValueError(f"Duplicate mouse/session ID {p['subject_id']} in study; use a distinct session ID for repeat injections")
        result['records'][sid]={'plan':deepcopy(p),'measurements':empty_measurements()}
    # A batch ID is a unique stock vial identity. Do not mix inconsistent snapshots.
    budgets={}
    for r in result['records'].values():
        p=r['plan']; key=p['batch_id']; signature=(p['radionuclide'],p['half_life_min'],p['stock_MBq'],p['stock_mL'],p['stock_assay_time'],p['reserve_uL'],p['tracer'])
        if key not in budgets: budgets[key]=[signature,0]
        if budgets[key][0]!=signature: raise ValueError(f'Batch {key}: stock snapshot differs from registered plans. Use a unique vial/batch ID or restore the original stock inputs.')
        budgets[key][1]+=p['stock_consumed_uL']
        if budgets[key][1]>p['stock_mL']*1000-p['reserve_uL']+1e-8: raise ValueError(f'Batch {key}: registered plans would exceed usable stock volume')
    return result

def evaluate(record):
    p=record['plan']; m={**empty_measurements(),**record['measurements']}; h=p['half_life_min']; ref=p['planned_injection_time']
    out={**p,**m,'pre_at_injection_MBq':None,'residual_at_injection_MBq':None,'net_MBq':None,'estimated_pre_at_injection_MBq':None,'estimated_net_MBq':None,'residual_pct':None,'net_MBq_kg':None,'estimated_net_MBq_kg':None,'status':'Incomplete','issues':'','activity_basis':'Not calculated','planned_time_prediction_MBq':p['planned_MBq']}
    try:
        for k in ('pre_time','injection_time','residual_time'):
            out[k]=resolve_time(m[k],ref) if m[k] else ''
        pre=optional(m['pre_MBq'],'measured pre-assay'); res=optional(m['residual_MBq'],'measured residual')
        weight=optional(m['actual_body_mass_g'],'actual weight',True); optional(m['actual_volume_uL'],'actual volume',True)
        t=out['injection_time']; a=out['pre_time']; b=out['residual_time']
        if not t: out['issues']='Confirm actual injection time'; return out
        if minutes(p['prep_time'],t)<0: raise ValueError('Actual injection precedes planned preparation reference')
        out['estimated_pre_at_injection_MBq']=at(p['prep_MBq'],p['prep_time'],t,h)
        if a and minutes(a,t)<0: raise ValueError('Measured pre-assay is after injection')
        if b and minutes(t,b)<0: raise ValueError('Residual assay is before injection')
        if pre is not None and a: out['pre_at_injection_MBq']=at(pre,a,t,h)
        if res is not None and b: out['residual_at_injection_MBq']=at(res,b,t,h)
        r=out['residual_at_injection_MBq']
        if r is None: out['issues']='Enter measured residual and residual time'; return out
        if (pre is None)!=(not a): out['issues']='Complete both measured pre-assay fields or clear both to use estimate'; return out
        q=out['pre_at_injection_MBq']
        if q is None:
            net=out['estimated_pre_at_injection_MBq']-r
            if net<=0: raise ValueError('Residual exceeds or equals predicted filled activity')
            out.update(estimated_net_MBq=net,status='Estimated',activity_basis='Planned fill minus measured residual',issues='Pre-injection assay not measured; not a verified injected activity')
            if weight: out['estimated_net_MBq_kg']=1000*net/weight
        else:
            net=q-r
            if net<=0: raise ValueError('Residual exceeds or equals measured filled activity')
            out.update(net_MBq=net,residual_pct=100*r/q,status='Calculated',activity_basis='Measured pre and residual',issues='')
            if weight: out['net_MBq_kg']=1000*net/weight
        return out
    except (ValueError,TypeError,OverflowError) as exc:
        out.update(status='Review',issues=str(exc)); return out

def restore_project(data):
    if not isinstance(data,dict) or data.get('schema')!=SCHEMA or not isinstance(data.get('records'),dict): raise ValueError('Not a linked syringe project')
    if len(data['records'])>10000: raise ValueError('Too many records')
    restored=new_project()
    for sid,r in data['records'].items():
        p=r['plan']
        rebuilt=make_plan(p,sid,p['subject_id'],p['prep_time'],p['planned_injection_time'],p['target_value'],p['planned_volume_uL'],p.get('planned_body_mass_g'),p.get('scan_group'),p.get('extra_loss_uL',0),p['study_id'],p['target_mode'],p.get('molar_activity_GBq_umol'),p.get('molecular_weight_g_mol'),p.get('molar_activity_reference_time'),p.get('planned_scan_start_time'),p.get('planned_scan_end_time'))
        # Rebuild from original inputs; retain no untrusted derived values.
        restored=add_plans(restored,[rebuilt]); restored['records'][sid]['measurements']={k:r['measurements'].get(k,v) for k,v in empty_measurements().items()}
        for k,v in restored['records'][sid]['measurements'].items():
            if k in ('pre_MBq','residual_MBq','actual_body_mass_g','actual_volume_uL'): optional(v,k) # preserve zero-valued unfinished entries; evaluate() flags invalid weights/volumes
            elif not isinstance(v,str): raise ValueError(f'Invalid {k} in backup')
    return restored


def workflow_counts(project):
    records=list(project['records'].values())
    prepared=0; measured=0; estimated=0
    for r in records:
        m=r['measurements']; p=r['plan']
        try:
            if m.get('pre_time') and optional(m.get('pre_MBq'),'filled assay',True) is not None:
                resolve_time(m['pre_time'],p['planned_injection_time']); prepared+=1
        except (ValueError,TypeError,OverflowError): pass
        status=evaluate(r)['status']
        measured+=status=='Calculated'; estimated+=status=='Estimated'
    return dict(registered=len(records),assayed=prepared,measured=measured,estimated=estimated)
