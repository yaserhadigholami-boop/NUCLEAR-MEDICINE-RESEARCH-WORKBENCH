"""Shared syringe register: stable IDs, frozen plans and actual observations."""
import json
from html import escape
import pandas as pd
import streamlit as st
from linked_core import new_project, add_plans, make_plan, evaluate, restore_project, optional, workflow_counts
from injection_core import normalize_clock, resolve_time
from ui import download_df, download_json, metric_card, time_entry

KEY='linked_syringe_project'
REV='linked_syringe_revision'

def project():
    if KEY not in st.session_state: st.session_state[KEY]=new_project()
    return st.session_state[KEY]

def register(plans):
    try:
        st.session_state[KEY]=add_plans(project(),plans)
        st.session_state['linked_notice']=f'Registered {len(plans)} syringe(s). Continue to tab 02 to record filled-syringe assays, then tab 03 for injection.'
        st.session_state['linked_selected_sid']=plans[0]['syringe_id']
        st.rerun()
    except (ValueError,TypeError,OverflowError) as e: st.error(str(e))

def plan_from_existing(meta, syringe_id, subject_id, prep_time, planned_time, target, volume, weight=None, group=None, loss=0, mode='MBq', scan_start=None, scan_end=None):
    return make_plan(meta,syringe_id,subject_id,prep_time,planned_time,target,volume,weight,group,loss,meta.get('linked_study_id','Study'),mode,meta.get('linked_molar'),meta.get('linked_mw'),meta.get('linked_molar_time'),scan_start,scan_end)

def fmt(x,unit='MBq'):
    return '—' if x is None else f'{x:.5g} {unit}'

def sidebar_settings():
    st.subheader('Linked study settings')
    study=st.text_input('Study ID for new syringe records','STUDY-01',key='linked_study')
    with st.expander('Tracer mass / molar activity (optional)'):
        enabled=st.checkbox('Record tracer chemistry',key='linked_chem_enabled')
        molar=mw=mt=None
        if enabled:
            basis=st.radio('Activity per amount',['Molar activity (GBq/µmol)','Specific activity (MBq/µg)'],key='linked_chem_basis')
            val=st.number_input(basis,min_value=0.,value=None,format='%.6f',key='linked_chem_value_'+basis)
            mw=st.number_input('Molecular weight (g/mol)',min_value=0.,value=None,format='%.4f',key='linked_mw')
            mt=time_entry('Activity reference time (blank = stock assay)','linked_mt')
            if val is not None and val>0:
                if basis.startswith('Molar'): molar=val
                elif mw is not None and mw>0: molar=val*mw/1000
                else: st.warning('Specific activity conversion requires molecular weight. Chemistry values are not calculated until supplied.')
            if mw==0: mw=None
            st.caption('Mass is a calculated filled-tracer amount, not measured injected mass. Assumes homogeneous stock and no chemical loss; the reference time must match the supplied molar/specific activity.')
    return dict(linked_study_id=study,linked_molar=molar,linked_mw=mw,linked_molar_time=mt)

def commit(sid,k,w):
    v=st.session_state[w]
    if k in ('pre_time','injection_time','residual_time'):
        v=normalize_clock(v); st.session_state[w]=v
    project()['records'][sid]['measurements'][k]=v

def fields(sid,keys,context):
    r=project()['records'][sid]; m=r['measurements']; p=r['plan']; rev=st.session_state.get(REV,0)
    numeric={'pre_MBq':'Measured filled syringe activity (MBq)','residual_MBq':'Measured residual (MBq)','actual_body_mass_g':'Actual mouse weight (g)','actual_volume_uL':'Actual delivered volume (µL)'}
    labels={'pre_time':'Actual filled-syringe assay time','injection_time':'Actual injection time','residual_time':'Residual assay time','injection_notes':'Injection observations / deviations','injection_operator':'Injection operator initials','calibrator_id':'Dose calibrator / geometry ID'}
    for k in keys:
        w=f'linked_{rev}_{context}_{sid}_{k}'
        # Synchronize only before widget instantiation, including edits from the other screen.
        st.session_state[w]=m[k]
        if k in numeric:
            st.number_input(numeric[k],value=None,min_value=0.,step=.01,format='%.6f',key=w,on_change=commit,args=(sid,k,w))
        else:
            st.text_input(labels[k],value=None,key=w,on_change=commit,args=(sid,k,w),placeholder=('Planned '+p['planned_injection_time'][11:19]+' — type actual' if k=='injection_time' else 'HHMMSS or ISO timestamp') if k.endswith('_time') else None)

def workflow_summary():
    counts=workflow_counts(project())
    a,b,c=st.columns(3)
    with a: metric_card('01 / Registered plans',counts['registered'],'time','Daily planner → shared syringe IDs')
    with b: metric_card('02 / Filled assays recorded',f"{counts['assayed']} / {counts['registered']}",'fill','Measured activity + assay time')
    with c: metric_card('03 / Measured injections',f"{counts['measured']} / {counts['registered']}",'activity',f"{counts['estimated']} estimated only")
    if notice:=st.session_state.pop('linked_notice',None): st.success(notice)

def select_syringe(key):
    st.session_state['linked_selected_sid']=st.session_state[key]

def pick(context):
    rec=project()['records']
    if not rec: return None
    key='linked_pick_'+context
    sid=st.session_state.get('linked_selected_sid')
    if sid not in rec: sid=next(iter(rec))
    st.session_state[key]=sid
    return st.selectbox('Select registered syringe',list(rec),format_func=lambda sid:f"{sid}  |  {rec[sid]['plan']['subject_id']}  |  {rec[sid]['plan']['radionuclide']}  |  {rec[sid]['plan']['planned_injection_time'][11:19]}",key=key,on_change=select_syringe,args=(key,))

def plan_summary(p):
    st.markdown(f'<div class="ir-live-title"><b>{escape(p["syringe_id"])} · {escape(p["subject_id"])}</b><span>{escape(p["radionuclide"])} / {escape(p["batch_id"])}</span></div>',unsafe_allow_html=True)
    a,b,c,d=st.columns(4)
    with a: metric_card('Planned filled activity',fmt(p['planned_MBq']),'activity','At planned injection')
    with b: metric_card('Stock withdrawal',fmt(p['stock_uL'],'µL'),'volume','From frozen stock plan')
    with c: metric_card('Buffer / diluent',fmt(p['buffer_uL'],'µL'),'fill','Total fill: '+fmt(p['planned_volume_uL'],'µL'))
    with d: metric_card('Planned injection',p['planned_injection_time'][11:19],'time','Weight: '+fmt(p['planned_body_mass_g'],'g'))
    if p.get('planned_scan_start_time'):
        st.caption(f"Scan group {p['scan_group']} · planned PET {p['planned_scan_start_time']} → {p['planned_scan_end_time']}")
    st.caption(f"Preparation reference: {p['prep_time']} · planned injection: {p['planned_injection_time']}")
    a,b=st.columns([1,2])
    with a: metric_card('Predicted activity at preparation',fmt(p['prep_MBq']),'fill','Not a measured syringe assay')
    with b:
        share=max(0,min(100,100*p['stock_uL']/p['planned_volume_uL']))
        st.markdown(f'<div class="nm-card" style="--accent:#87CFFF"><div class="nm-label">Syringe composition · {escape(fmt(p["planned_volume_uL"],"µL"))} total</div><div class="ir-bar" style="height:24px"><div style="width:{share:.8f}%;background:#66D9CC"></div><div style="width:{100-share:.8f}%;background:#82B9F4"></div></div><div class="ir-legend"><span style="color:#8BE9DA">Stock {share:.1f}%</span><span style="color:#A8D4FF">Buffer {100-share:.1f}%</span></div></div>',unsafe_allow_html=True)
    if p['planned_tracer_nmol'] is not None:
        a,b,c=st.columns(3); a.metric('Planned tracer amount',fmt(p['planned_tracer_nmol'],'nmol')); b.metric('Planned tracer mass',fmt(p['planned_tracer_mass_ug'],'µg')); c.metric('Specific activity at reference',fmt(p['planned_specific_activity_MBq_ug'],'MBq/µg'))
        st.caption('Chemistry reference: '+str(p['molar_activity_reference_time'])+' · filled tracer amount only; no claim of delivered mass.')

def worksheet(meta):
    st.markdown('<div class="plan-banner"><div class="plan-kicker">02 / PREPARE & REGISTER</div><div class="plan-heading">Syringe preparation register</div><div>One ID links preparation, animal, timing and measured injection.</div></div>',unsafe_allow_html=True)
    st.caption('Register a new syringe here or from Single preparation, Batch & inventory or Daily imaging planner. Plans are frozen when saved; changing the sidebar does not change previously registered syringes.')
    with st.expander('Create an individual linked syringe',expanded=not project()['records']):
        a,b,c=st.columns(3)
        with a:
            sid=st.text_input('Unique syringe ID','S001',key='lp_sid'); subject=st.text_input('Mouse / session ID','M001',key='lp_subject'); weight=st.number_input('Mouse weight for planning (g)',min_value=0.,value=None,format='%.3f',key='lp_weight')
        with b:
            mode=st.radio('Protocol target basis',['MBq','MBq/kg','MBq/mL'],key='lp_mode'); target=st.number_input('Approved filled activity target ('+mode+')',min_value=0.,value=None,format='%.6f',key='lp_target_'+mode); vol=st.number_input('Filled volume (µL)',min_value=0.,value=None,format='%.3f',key='lp_vol')
        with c:
            prep=time_entry('Preparation time','lp_prep',base=meta['stock_assay_time']); inj=time_entry('Planned injection time','lp_inj',base=meta['stock_assay_time']); loss=st.number_input('Additional stock loss (µL)',min_value=0.,value=0.,key='lp_loss')
        if target and vol and prep and inj:
            try:
                p=plan_from_existing(meta,sid,subject,prep,inj,target,vol,weight,loss=loss,mode=mode)
                plan_summary(p)
                if st.button('Register this syringe',type='primary',key='lp_register'): register([p])
            except (ValueError,TypeError,OverflowError) as e: st.warning(str(e))
        else: st.info('Enter the approved target, filled volume and both times to preview the calculation.')
    if not project()['records']: return
    st.caption('The selection below is shared with tab 03. Record the actual assay before moving to injection.')
    sid=pick('prep'); p=project()['records'][sid]['plan']; plan_summary(p)
    st.markdown('#### Record the actual filled-syringe assay (optional at planning)')
    st.caption('Record the measured activity and its assay time here once prepared. They carry into Injection records, so only actual injection time and residual measurements need entry there. Never enter the predicted value as a measured assay.')
    a,b=st.columns(2)
    with a: fields(sid,['pre_MBq'],'prep')
    with b: fields(sid,['pre_time','calibrator_id'],'prep')
    st.caption('Enter six digits (e.g. 120344) and press Enter or Tab. Clock-only assay times use the planned injection date; enter a full ISO timestamp for another date.')
    df=pd.DataFrame([r['plan'] for r in project()['records'].values()]); st.dataframe(df[['syringe_id','subject_id','batch_id','planned_body_mass_g','planned_injection_time','planned_scan_start_time','planned_scan_end_time','planned_MBq','stock_uL','buffer_uL','planned_tracer_nmol','planned_tracer_mass_ug']],hide_index=True,use_container_width=True)
    download_df(df,'linked_syringe_preparations')
    for i,((study,batch,iso),group) in enumerate(df.groupby(['study_id','batch_id','radionuclide'],sort=False)):
        st.caption(f'Planned protocol handoff: {study} / {batch} / {iso}')
        download_df(group,'linked_planned_handoff_'+str(i+1))

def linked_injections():
    st.markdown('<div class="plan-banner"><div class="plan-kicker">03 / ADMINISTER & RECONCILE</div><div class="plan-heading">Linked injection records</div><div>Select a syringe, confirm injection time and record residual activity.</div></div>',unsafe_allow_html=True)
    with st.expander('Restore linked study backup',expanded=False):
        up=st.file_uploader('Linked syringe project JSON',type='json',key='linked_restore_file'); confirm=st.checkbox('Replace current linked records with this backup',key='linked_restore_confirm')
        if st.button('Restore linked study',disabled=not up or not confirm,key='linked_restore'):
            try:
                st.session_state[KEY]=restore_project(json.loads(up.getvalue())); st.session_state[REV]=st.session_state.get(REV,0)+1; st.rerun()
            except (ValueError,TypeError,KeyError,OverflowError) as e: st.error(str(e))
    sid=pick('inj')
    if sid is None:
        st.info('No registered syringes yet. Open Syringe preparation register, Single preparation, Batch & inventory or Daily imaging planner to register syringe IDs. You can also use the independent injection register below.'); return
    r=project()['records'][sid]; p=r['plan']; plan_summary(p)
    a,b,c=st.columns(3)
    with a:
        st.markdown('<div class="ir-step ir-pre">01 · FILLED SYRINGE ASSAY</div>',unsafe_allow_html=True)
        st.caption('Imported from preparation; edit if necessary.')
        fields(sid,['pre_MBq','pre_time'],'inj')
    with b:
        st.markdown('<div class="ir-step ir-net">02 · ACTUAL INJECTION</div>',unsafe_allow_html=True)
        if st.button('Use planned time as actual',key='linked_confirm_time_'+sid):
            r['measurements']['injection_time']=p['planned_injection_time']; st.rerun()
        fields(sid,['injection_time'],'inj')
    with c:
        st.markdown('<div class="ir-step ir-res">03 · RESIDUAL ASSAY</div>',unsafe_allow_html=True)
        fields(sid,['residual_MBq','residual_time'],'inj')
    st.caption('Type HHMMSS then Enter or Tab to insert colons. Clock-only entries use the planned injection date and offset; use full ISO timestamps across midnight or a different date. Use the planned-time button only if it is the actual injection time.')
    with st.expander('Actual mouse weight, delivered volume, operator and notes'):
        if p['planned_body_mass_g'] is not None and st.button('Confirm planned weight as actual',key='linked_confirm_weight_'+sid):
            r['measurements']['actual_body_mass_g']=p['planned_body_mass_g']; st.rerun()
        a,b=st.columns(2)
        with a: fields(sid,['actual_body_mass_g','actual_volume_uL'],'inj')
        with b: fields(sid,['injection_operator','calibrator_id','injection_notes'],'inj')
    result=evaluate(r)
    est=result['pre_at_injection_MBq'] is None
    a,b,c=st.columns(3)
    with a:
        st.markdown('<div class="ir-step ir-pre">DECAY-CORRECTED FILL</div>',unsafe_allow_html=True)
        metric_card('Predicted fill' if est else 'Measured fill',fmt(result['estimated_pre_at_injection_MBq'] if est else result['pre_at_injection_MBq']),'fill','At actual injection time')
    with b:
        st.markdown('<div class="ir-step ir-res">CORRECTED RESIDUAL</div>',unsafe_allow_html=True); metric_card('Measured residual at injection',fmt(result['residual_at_injection_MBq']),'residual','Back-corrected to injection')
    with c:
        st.markdown('<div class="ir-step ir-net">NET ACTIVITY AT INJECTION</div>',unsafe_allow_html=True); metric_card('Estimated net (not verified)' if est else 'Measured net delivery',fmt(result['estimated_net_MBq'] if est else result['net_MBq']),'warning' if est else 'activity','Fill minus residual')
    if result['status']=='Calculated':
        st.success('Measured pre-assay and residual reconciled to actual injection time.')
        st.progress(1-result['residual_pct']/100,text=f"{100-result['residual_pct']:.2f}% net syringe delivery · {result['residual_pct']:.2f}% residual")
        a,b=st.columns(2)
        with a: metric_card('Residual fraction',f"{result['residual_pct']:.2f}%",'residual','At actual injection time')
        with b: metric_card('Measured net / actual weight',fmt(result['net_MBq_kg'],'MBq/kg'),'activity','Actual weight required')
    elif result['status']=='Review': st.error(result['issues'])
    else: st.warning(result['issues'])
    results=[evaluate(r) for r in project()['records'].values()]; df=pd.DataFrame(results)
    for col in ('planned_MBq','net_MBq','estimated_net_MBq','pre_at_injection_MBq','estimated_pre_at_injection_MBq','residual_at_injection_MBq'):
        df[col]=pd.to_numeric(df[col],errors='coerce')
    st.markdown('#### All syringes · calculated injection records')
    show=['syringe_id','subject_id','status','net_MBq','estimated_net_MBq','planned_injection_time','injection_time','planned_MBq','pre_at_injection_MBq','estimated_pre_at_injection_MBq','residual_at_injection_MBq','issues']
    labels={'net_MBq':'Measured net (MBq)','estimated_net_MBq':'Estimated net (MBq)','pre_at_injection_MBq':'Measured corrected fill (MBq)','estimated_pre_at_injection_MBq':'Predicted corrected fill (MBq)','residual_at_injection_MBq':'Corrected residual (MBq)'}
    st.dataframe(df[show],hide_index=True,use_container_width=True,column_config={k:st.column_config.NumberColumn(v,format='%.5f') for k,v in labels.items()})
    a,b,c=st.columns(3); a.metric('Registered syringes',len(df)); b.metric('Measured complete',int(df.status.eq('Calculated').sum())); c.metric('Estimated only',int(df.status.eq('Estimated').sum()))
    st.progress(float(df.status.eq('Calculated').mean()),text='Measured record completion')
    import altair as alt
    plot=df.melt(id_vars=['syringe_id'],value_vars=['planned_MBq','net_MBq','estimated_net_MBq'],var_name='Activity basis',value_name='MBq').dropna(subset=['MBq'])
    if not plot.empty:
        chart=alt.Chart(plot).mark_bar(cornerRadiusEnd=3).encode(x=alt.X('syringe_id:N',title='Syringe ID'),xOffset='Activity basis:N',y=alt.Y('MBq:Q',title='Activity (MBq)'),color=alt.Color('Activity basis:N',scale=alt.Scale(domain=['planned_MBq','net_MBq','estimated_net_MBq'],range=['#82B9F4','#60D6BC','#F8BC71'])),tooltip=['syringe_id','Activity basis','MBq']).properties(height=260)
        st.altair_chart(chart,use_container_width=True)
    st.markdown('#### Study exports')
    st.caption('The complete CSV preserves estimates separately from measured net activity. Only measured records are eligible for PET/gamma-counting import. Back up the entire linked study before closing the app.')
    download_df(df,'linked_injection_study_records'); download_json(project(),'linked_syringe_study')
    measured=df[df.status.eq('Calculated')]
    if not measured.empty:
        for i,((study,batch,iso),group) in enumerate(measured.groupby(['study_id','batch_id','radionuclide'],sort=False)):
            st.caption(f'Measured handoff: {study} / {batch} / {iso}')
            download_df(group,'linked_measured_handoff_'+str(i+1))
