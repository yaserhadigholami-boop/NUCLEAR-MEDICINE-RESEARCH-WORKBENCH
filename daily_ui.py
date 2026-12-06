"""Streamlit daily imaging planner."""
import pandas as pd
import numpy as np
import altair as alt
import streamlit as st
from daily_core import daily_plan
from nucmed_core import add_minutes, decay, minutes
from injection_core import resolve_time
from ui import download_df, download_json, time_entry, metric_card
from linked_ui import plan_from_existing, register

PALETTE=['#66D9CC','#F8BC71','#B7A4F7','#318269']

def daily_planner(metadata):
    st.session_state['daily_injection_plan']=[]
    st.markdown('''<div class="plan-banner"><div class="plan-kicker">01 / DAILY IMAGING PLANNING</div><div class="plan-heading">One stock. A full imaging day.</div><div>Compare single-mouse and three-mouse acquisitions, plan each filled syringe, and see the physical activity budget before the session.</div></div>''',unsafe_allow_html=True)
    st.caption('Planning assumptions only. Choose activity and filled volume from your approved protocol. Capacity is not a recommended administered activity or an image-quality threshold.')
    st.markdown('#### 1 · Study schedule')
    a,b,c=st.columns(3)
    with a:
        n=st.number_input('Number of mice / syringes',1,300,10,key='day_n')
        mode=st.radio('Scanner mode (Si78)', ['Single mouse','Up to 3 mice simultaneously'],index=1,key='day_mode')
        parallel=1 if mode=='Single mouse' else 3
        prefix=st.text_input('Subject ID prefix','M',key='day_prefix')
    with b:
        scan=st.number_input('Acquisition per group (min)',min_value=.1,value=20.,key='day_scan')
        gap=st.number_input('Gap between scans (min)',min_value=0.,value=10.,key='day_gap',help='From end of one acquisition to start of the next; includes turnaround, not uptake.')
        uptake=st.number_input('Injection-to-scan delay (min)',min_value=0.,value=0.,key='day_uptake')
    with c:
        start_mode=st.radio('First injection timing',['Minutes after stock assay','Clock time (HHMMSS)'],key='day_start_mode')
        first_error=None
        if start_mode.startswith('Minutes'):
            first=st.number_input('First injection after stock assay (min)',min_value=0.,value=15.,key='day_first')
        else:
            raw=time_entry('First planned injection time','day_first_clock',base=metadata['stock_assay_time'])
            try:
                first=minutes(metadata['stock_assay_time'],resolve_time(raw,metadata['stock_assay_time']))
                if first<0: raise ValueError('First injection precedes stock assay; verify date and time.')
            except (ValueError,TypeError) as e:
                first_error=str(e); first=0.
        prep=st.number_input('Preparation lead before injection (min)',min_value=0.,value=5.,key='day_prep')
        method=st.radio('Preparation timing',['Prepare each scan group','Prepare all syringes together'],key='day_method')
    st.markdown('#### 2 · Activity and volume budget')
    a,b,c=st.columns(3)
    with a:
        volume=st.number_input('Filled volume per syringe (µL; 0 = not set)',min_value=0.,value=0.,key='day_vol')
    with b:
        target=st.number_input('Protocol target at injection (MBq; 0 = capacity only)',min_value=0.,value=0.,format='%.6f',key='day_target')
    with c:
        loss=st.number_input('Additional stock loss per syringe (µL)',min_value=0.,value=0.,key='day_loss',help='Additional stock removed but not in filled syringe. Not an injected residual correction.')
    st.caption('Stock assay, half-life, reserve and validated withdrawal limit come from the sidebar. This planner does not deduct stock from other tabs.')
    if first_error: st.warning(first_error); return
    if volume<=0:
        st.info('Enter the approved filled volume to calculate a physical capacity and compare scanner modes.'); return
    if not prefix.strip(): st.error('Enter a subject ID prefix.'); return
    try:
        def calc(p):
            return daily_plan(n,p,metadata['stock_MBq'],metadata['stock_mL'],metadata['half_life_min'],first,scan,gap,uptake,prep,method.startswith('Prepare all'),volume,target,metadata['reserve_uL'],loss,metadata['minimum_draw_uL'])
        plans={1:calc(1),3:calc(3)}; r=plans[parallel]
        t0=metadata['stock_assay_time']; df=pd.DataFrame(r['rows'])
        df['subject_id']=[f'{prefix.strip()}{i+1:03d}' for i in range(n)]
        for name in ['prep','injection','scan_start','scan_end']:
            df[name+'_time']=df[name+'_min'].map(lambda m:add_minutes(t0,m))
        st.session_state['daily_injection_plan']=[{'subject_id':row['subject_id'],'scan_group':row['scan_group'],'planned_injection_time':row['injection_time'],'planned_MBq':row['planned_MBq'],'planned_volume_uL':row['final_uL']} for row in df.astype(object).where(pd.notna(df),None).to_dict('records')]
        st.caption('Register the daily syringes in section 7, then continue to tab 02 for filled assays and tab 03 for actual injection. Planning values are never treated as actual measurements.')
        st.markdown('#### 3 · Feasibility dashboard')
        a,b,c,d=st.columns(4)
        with a: metric_card('Scan groups',r['groups'],'neutral',f'{n} mice / capacity {parallel}')
        with b: metric_card('Last scan ends',add_minutes(t0,r['finish_min'])[11:16],'time','Nominal schedule')
        with c: metric_card('Max. equal filled activity',f"{r['maximum_equal_MBq']:.4g} MBq",'activity','Physical capacity only')
        with d: metric_card('Minimum starting stock',f"{r['minimum_stock_MBq']:.4g} MBq" if r['minimum_stock_MBq'] is not None else 'Set target' if not target else 'Infeasible','warning','At stock assay time')
        st.caption(f"End: {add_minutes(t0,r['finish_min'])} · Binding upper limit: {r['limiting']}. Capacity assumes the same filled activity at each injection time; not net delivered activity. Minimum starting stock is at the assay time, for the entered starting volume.")
        if r['issues']:
            for issue in r['issues']: st.warning(issue)
        elif target: st.success('Mathematical volume and inventory checks passed. Verify independently against your protocol and actual assays.')
        else: st.info('Capacity-only view; enter a protocol target to calculate individual stock and diluent volumes.')
        if metadata['minimum_draw_uL']>0:
            st.write(f"Direct-withdrawal lower bound at current concentration: **{r['minimum_equal_MBq']:.4g} MBq** per syringe (pipetting constraint, not a biological minimum).")
        if uptake>gap and r['groups']>1:
            st.info('Uptake for later groups can overlap earlier acquisitions; check staffing and animal handling resources.')
        if prep+uptake>gap and r['groups']>1 and not method.startswith('Prepare all'):
            st.caption('Later preparation may overlap earlier acquisitions. Preparation lead is an assumed scheduling allowance, not a measured task duration.')
        st.markdown('#### 4 · Single versus triple acquisition')
        comparison=pd.DataFrame([{'Mode':label,'Scan groups':x['groups'],'Last injection (+min)':x['last_injection_min'],'Final scan end (+min)':x['finish_min'],'Max equal MBq':x['maximum_equal_MBq'],'Minimum stock MBq':x['minimum_stock_MBq'],'Target checks':('Pass' if x['feasible'] else 'Review') if target else ('Review' if x['issues'] else 'Capacity only')} for label,x in [('Single mouse',plans[1]),('Three mice',plans[3])]])
        st.dataframe(comparison,hide_index=True,use_container_width=True)
        st.caption(f"Three-mouse mode saves {plans[1]['finish_min']-plans[3]['finish_min']:.1f} minutes under these assumptions. A partially filled last group is allowed. Each group is assumed to inject at the same nominal time.")
        compchart=alt.Chart(comparison).mark_bar(cornerRadiusEnd=5).encode(x=alt.X('Max equal MBq:Q',title='Physical capacity (MBq per filled syringe at injection)'),y=alt.Y('Mode:N',sort=['Single mouse','Three mice'],title=None),color=alt.Color('Mode:N',scale=alt.Scale(domain=['Single mouse','Three mice'],range=['#B7A4F7','#66D9CC']),legend=None),tooltip=['Mode','Max equal MBq','Scan groups']).properties(height=115)
        st.altair_chart(compchart,use_container_width=True)
        st.markdown('#### 5 · Imaging timeline')
        group=df.groupby('scan_group',sort=True).agg(prep_min=('prep_min','first'),injection_min=('injection_min','first'),scan_start_min=('scan_start_min','first'),scan_end_min=('scan_end_min','first'),mice=('subject_id',lambda s:', '.join(s))).reset_index()
        seg=[]; pts=[]
        for _,g in group.iterrows():
            label=f"Group {int(g.scan_group):03d}"
            for stage,start,end in [('Prepared hold',g.prep_min,g.injection_min),('Uptake',g.injection_min,g.scan_start_min),('PET acquisition',g.scan_start_min,g.scan_end_min)]:
                if end>start: seg.append(dict(Group=label,Stage=stage,Start=start,End=end,Subjects=g.mice))
            pts.append(dict(Group=label,Injection=g.injection_min,Subjects=g.mice))
        phases=alt.Chart(pd.DataFrame(seg)).mark_bar(size=16,cornerRadius=3).encode(x=alt.X('Start:Q',title='Minutes after stock assay',scale=alt.Scale(zero=True)),x2='End:Q',y=alt.Y('Group:N',sort='ascending',title=None),color=alt.Color('Stage:N',scale=alt.Scale(domain=['Prepared hold','Uptake','PET acquisition'],range=['#A9B9C8','#F8BC71','#B7A4F7']),legend=alt.Legend(orient='bottom')),tooltip=['Group','Stage','Start','End','Subjects'])
        points=alt.Chart(pd.DataFrame(pts)).mark_point(filled=True,color='#66D9CC',shape='diamond',size=65).encode(x='Injection:Q',y=alt.Y('Group:N',sort='ascending'),tooltip=['Group','Injection','Subjects'])
        st.altair_chart((phases+points).properties(height=min(900,max(145,28*r['groups']))).interactive(),use_container_width=True)
        st.caption('Diamonds mark nominal injections. Prepared-hold bars indicate time from preparation to injection, not preparation workload. Times assume group-level simultaneous injection; real timestamps must be recorded separately.')
        st.markdown('#### 6 · Decay and syringe preparation')
        a,b=st.columns(2)
        curve=pd.DataFrame({'Minutes':np.linspace(0,r['finish_min'],250)})
        curve['Stock concentration (MBq/mL)']=curve.Minutes.map(lambda m:decay(metadata['stock_MBq']/metadata['stock_mL'],m,metadata['half_life_min']))
        line=alt.Chart(curve).mark_line(color='#66D9CC',strokeWidth=3).encode(x=alt.X('Minutes:Q',title='Minutes after stock assay'),y=alt.Y('Stock concentration (MBq/mL):Q',title='Stock concentration (MBq/mL)'),tooltip=['Minutes','Stock concentration (MBq/mL)'])
        dots=alt.Chart(df).mark_circle(color='#F8BC71',size=65).encode(x=alt.X('injection_min:Q',title='Minutes after stock assay'),y=alt.Y('stock_concentration_MBq_mL:Q',title='Stock concentration (MBq/mL)'),tooltip=['subject_id','injection_time','stock_concentration_MBq_mL'])
        with a: st.altair_chart((line+dots).properties(height=240),use_container_width=True); st.caption('Concentration of homogeneous stock, independent of proportional withdrawals.')
        with b:
            if target:
                valid=df[df.buffer_uL>=-1e-9].copy(); valid['buffer_uL']=valid.buffer_uL.clip(lower=0)
                long=valid.melt(id_vars=['subject_id','scan_group'],value_vars=['stock_uL','buffer_uL'],var_name='Component',value_name='Volume')
                if len(long):
                    bar=alt.Chart(long).mark_bar().encode(x=alt.X('subject_id:N',title='Syringe',sort='ascending'),y=alt.Y('Volume:Q',title='Filled volume (µL)',stack='zero'),color=alt.Color('Component:N',scale=alt.Scale(domain=['stock_uL','buffer_uL'],range=['#66D9CC','#82B9F4']),legend=alt.Legend(orient='bottom')),tooltip=['subject_id','Component','Volume'])
                    st.altair_chart(bar.properties(height=240),use_container_width=True)
                st.caption('Syringes requiring more stock than their filled volume are omitted from this chart and flagged in the table.')
            else: st.info('Enter a target activity to display stock/diluent proportions.')
        if target:
            a,b,c=st.columns(3); a.metric('Stock withdrawn',f"{r['target_stock_draw_uL']:.1f} µL"); b.metric('Extra stock losses',f"{r['total_loss_uL']:.1f} µL"); c.metric('Usable stock left',f"{r['remaining_usable_uL']:.1f} µL")
            st.caption('Negative remaining volume means a stock shortfall, not an available quantity. Reserved stock is excluded.')
        st.markdown('#### 7 · Syringe worksheet and protocol handoff')
        show=['subject_id','scan_group','prep_time','injection_time','scan_start_time','scan_end_time','hold_min','stock_fraction_at_injection','stock_concentration_MBq_mL','planned_MBq','final_uL','stock_uL','buffer_uL','prep_MBq','remaining_usable_uL','status']
        st.dataframe(df[show],hide_index=True,use_container_width=True,column_config={k:st.column_config.NumberColumn(format='%.4f') for k in ['stock_fraction_at_injection','stock_concentration_MBq_mL','planned_MBq','stock_uL','buffer_uL','prep_MBq','remaining_usable_uL']})
        export=df.assign(**metadata,scenario_status='PLAN ONLY' if r['feasible'] else 'REVIEW / CAPACITY ONLY',scanner_mode=mode,scan_duration_min=scan,turnaround_min=gap,uptake_min=uptake,preparation_mode=method,extra_loss_uL=loss)
        download_df(export,'daily_imaging_worksheet'); download_df(comparison,'scanner_mode_comparison')
        if r['feasible']:
            handoff=df[['subject_id','injection_time','planned_MBq','final_uL','scan_group']].rename(columns={'injection_time':'planned_injection_time','final_uL':'planned_volume_uL'}).assign(batch_id=metadata['batch_id'],radionuclide=metadata['radionuclide'],half_life_min=metadata['half_life_min'],tracer=metadata['tracer'],scan_delay_min=uptake,scan_duration_min=scan,scanner_capacity=parallel)
            download_df(handoff,'daily_protocol_handoff')
            st.markdown('##### Register daily syringe IDs')
            syringe_prefix=st.text_input('Unique syringe ID prefix','S',key='daily_syringe_prefix')
            animals=pd.DataFrame({'syringe_id':[f'{syringe_prefix}{i+1:03d}' for i in range(n)],'subject_id':df.subject_id,'weight_g':[None]*n})
            animals['weight_g']=pd.to_numeric(animals['weight_g'],errors='coerce')
            signature=[int(n),syringe_prefix,prefix]
            seed=st.session_state.get('session_daily_seed')
            if seed and seed['signature']==signature:
                animals=pd.DataFrame(seed['rows'],columns=['syringe_id','subject_id','weight_g'])
                animals['weight_g']=pd.to_numeric(animals['weight_g'],errors='coerce')
            entered=st.data_editor(animals,key='daily_link_animals_'+str(st.session_state.get('session_revision',0))+'_'+str(n)+'_'+syringe_prefix+'_'+prefix,hide_index=True,use_container_width=True,column_config={'weight_g':st.column_config.NumberColumn('Planning mouse weight (g)',min_value=0.,format='%.3f')})
            st.session_state['session_daily_draft']={'signature':signature,'rows':entered.astype(object).where(pd.notna(entered),None).to_dict('records')}
            st.caption('Edit actual mouse IDs and syringe IDs before registration. The registered preparation and injection exports use these edited IDs; the scenario worksheet above uses the original planning IDs. Weights are recorded for each mouse; this daily comparison uses the same entered MBq target for all mice. Use Batch & inventory or Syringe preparation register for individual MBq/kg targets.')
            if st.button('Register daily syringes → preparation register',key='daily_link',type='primary'):
                try:
                    plans=[plan_from_existing(metadata,entered.iloc[i].syringe_id,entered.iloc[i].subject_id,row.prep_time,row.injection_time,row.planned_MBq,row.final_uL,float(entered.iloc[i].weight_g) if pd.notna(entered.iloc[i].weight_g) else None,int(row.scan_group),loss,scan_start=row.scan_start_time,scan_end=row.scan_end_time) for i,row in enumerate(df.itertuples(index=False))]
                    register(plans)
                except (ValueError,TypeError,OverflowError) as e: st.error(str(e))
        st.caption('No clinical or animal-dose recommendation, no correction for delivered residual or tracer stability, and no guarantee of count statistics or image quality. Confirm simultaneous geometry, local scanner configuration, handling capacity and actual assays.')
    except (ValueError,OverflowError,ZeroDivisionError) as e:
        st.error(str(e))
