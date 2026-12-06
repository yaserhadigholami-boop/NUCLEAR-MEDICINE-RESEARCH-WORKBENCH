# V0.9.1 — imaging operations / linked preparation and injection

Extract this uniquely named folder and run from it so that Streamlit loads the included theme:

```bash
cd ~/Downloads/nucmed_workbench_v0_9_1
python3 -m pip install -r requirements.txt
python3 -m streamlit run dose_prep_v091.py --server.port 8510
```

Open http://localhost:8510. Confirm the banner **V0.9.1 · IMAGING OPERATIONS**.

## V0.9.1 sidebar contrast patch

The sidebar now uses explicit navy backgrounds and near-white headings, labels, field values, expandable headers, upload controls and buttons, with a teal save button. This is a presentation-only change; V0.9 session files and all calculations are unchanged. Run from the extracted folder for the included theme.

## Linked workflow

1. **01 · Daily imaging planner:** enter stock assay and study metadata in the sidebar. Set the number of mice, Si78 acquisition mode, acquisition duration, turnaround, uptake and preparation timing. The first planned injection can be entered as a clock (HHMMSS) or elapsed minutes. Enter approved study targets and filled volume. Review feasibility, timeline and worksheet. At the bottom edit unique syringe IDs, mouse/session IDs and optional planning weights, then click **Register daily syringes → preparation register**. The original scenario worksheet uses generated planning IDs; the linked exports use the registered IDs. Registration freezes stock, activity, preparation and planned injection/scan interval for each syringe. Inventory checks include existing registered plans.
2. **02 · Syringe preparation register:** select the syringe; the corresponding selection follows into tab 03. Review stock withdrawal, buffer, predicted preparation activity, planned injection and scan schedule. Record the actual measured filled-syringe assay and assay timestamp once prepared. These are automatically available in tab 03. Individual MBq, MBq/kg or MBq/mL targets and optional chemistry remain available here and in the independent calculators as before. Daily planner uses a common MBq target (not weight-normalised), with individual weights recorded.
3. **03 · Injection records · LIVE:** select or confirm the shared syringe. Confirm actual injection time (or use the planned time only if it actually occurred at that time) and enter measured residual and residual assay time. Activity reconciles automatically after committing each field. The all-syringe table shows measured and estimated net results separately. A measured filled assay is required for a measured result; planned fill minus measured residual is only an estimate. Actual weight and delivered volume may be confirmed separately. Net activity means net syringe delivery, not proof of systemic injection.
4. Download the full linked CSV and linked JSON project backup from tab 03. Restore the JSON in tab 03. V0.7 linked backups restore without scan intervals when those were not stored in that release. Older independent V0.6 records are still readable in the legacy independent injection workflow. Use the new sidebar session save to preserve all three main workflow tabs. No permanent database, automatic archival or multi-user synchronisation. Plans remain frozen when registered; no in-place plan editing/deletion.
5. PET/gamma protocol app: `python3 -m streamlit run protocol_app.py --server.port 8502`. Linked planned handoff now retains scan delay and duration if available. Only measured net records qualify for the measured handoff. Confirm actual weight/volume and match study/batch/isotope/subject IDs.

## V0.9 portable session save / reopen

At the top of the sidebar, open **Study session → Save / reopen session**. Name the session and click **Save complete session** to download a `.nucmed.json` file. Keep it in your study folder. To continue another day or on a different computer, upload that file in the same panel, tick the replacement confirmation, and click **Restore session**. The file preserves stock and tracer settings, main daily-planner inputs, edited daily mouse/syringe/weight draft, registered plans, measured preparation/injection records, selected syringe, and the independent legacy injection register if one exists. Derived linked results are rebuilt from the raw records on restore. The original stock reference date is retained; check it before planning new injections. Invalid files are rejected before replacing current records. Existing V0.8 register-only JSON files still restore via the existing tab-specific controls.

Save after committing input fields with Enter or Tab, and save again as the study progresses. This is a manual portable snapshot, not background autosave, a database, or a server-side study archive. Unregistered standalone calculator drafts, raw CSV uploads, and the separate PET/gamma protocol app are not included. The session contains study data, so store and share it according to institutional policy. Keep CSV exports for analysis.

The navigation tabs now use fixed high-contrast light text on slate buttons, with dark lettering on the active teal tab. Styling targets both the tab control and its nested text nodes, including hover/focus states. Actual browser rendering must still be checked locally.

## Time entry

For the main three tabs, enter six digits, e.g. `120344`, then press Enter or Tab. The field changes to `12:03:44`. Leading zeroes work, e.g. `091530`. Invalid values are not silently corrected. Automatic formatting occurs when the widget commits, not on each keystroke. Clock-only entries in the planner and new preparation plan use the stock-assay date/offset; actual linked assay and injection entries use the planned injection date/offset. Use a complete ISO timestamp with UTC offset when crossing midnight, changing dates or offsets. The sidebar stock-assay clock uses the initial session date/offset; use a complete timestamp to change date. Minute-based duration and independent calculator inputs retain their original meaning.

## Visual system

Dark navy surfaces, bright high-contrast text, teal net/target activity, light blue filled activity and volume, amber residual and stock requirements, violet timing. Native Streamlit tables and charts follow the supplied dark theme; run from the application folder. The theme also applies to the protocol app. Browser/user theme overrides may affect appearance. No custom frontend component is required.

## Verification and research limitations

97 numerical and workflow tests passed (`python3 -m unittest discover -v`); Python syntax checked. Streamlit and Altair are unavailable in the build environment, so browser rendering and actual widget interactions have not been verified. This is a research planning prototype, not clinical dispensing software. Independent verification of calculations, approved protocol targets, instrument QC, formulation stability and compatibility is required. Estimates are not measured doses. Chemistry calculations assume homogeneous stock and conserved modelled chemical amount; no prediction of delivered mass or biological safety. Nuclear data use the existing rounded parent half-lives; no decay-chain calculation.

---

Historical documentation (prior releases; see V0.9 instructions above):

# Nuclear Medicine Research Workbenches — v0.3

Two separate Streamlit entry points with a shared calculation library. Intended for research planning, phantom work, and preclinical PET/ex vivo study documentation. Not validated for clinical dispensing, patient dosing, animal protocol approval, or radiation safety decisions.

## Start locally

Extract the ZIP. Open a terminal in `nucmed_workbench` (the folder containing the Python files). Python 3.10–3.12 recommended.

macOS / Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run dose_prep_v091.py
```

Windows PowerShell (no activation required):

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run dose_prep_v091.py
```

Run the second app in a separate terminal with the same environment:

```sh
python -m streamlit run protocol_app.py --server.port 8502
```

On Windows substitute `.\.venv\Scripts\python.exe` for `python`. Run from the application folder so Streamlit finds the included dark theme. To deploy on Streamlit Community Cloud, upload the whole folder contents (including `.streamlit/config.toml` and `requirements.txt`) to one GitHub repository. Create two apps, selecting `dose_prep_v091.py` and `protocol_app.py` as their respective main files. No external API or account credentials are needed by the code. Use only non-identifying research data on hosted services, subject to institutional policy. The app does not automatically archive records.

## 1 — Radionuclide Preparation Workbench

- Select isotope or enter a validated custom half-life. Enter activity units, stock volume in mL, assay date/time, reserve and locally validated minimum transfer volume.
- Single preparation: target total activity or concentration, final volume (uL), preparation and target-use delays from stock assay. The result reports required stock withdrawal, diluent, activity at preparation and target time.
- Batch: editable / importable CSV, chronological preparation order, cumulative inventory and reserve checks. The target time can vary by preparation; rows with planning flags are not counted as allocated. Correct all flagged rows before using the batch.
- Intermediate dilution: independent two-stage plan with checks on both transfers. Not added to batch allocation. Requires validated homogeneous mixing, compatible diluent, and quantitative transfer.
- Physical decay chart and threshold time.
- Actual pre-/post-delivery assays: calculates net syringe delivery at actual delivery time. A residual measurement is not automatically evidence of systemic injection.
- CSV exports and single-plan JSON. Batch export includes a planning-only handoff CSV for the protocol app.

## 2 — PET & Gamma Counting Protocol Workbench

- Study metadata, approval references, model, groups, endpoints, tracer QC, handling, acquisition, reconstruction and statistical plan. No built-in recommended animal or patient dose.
- Per-subject/session schedule including injected activity and volume, uptake delay, scan start/end, collection and gamma-count start; dynamic frame timing and single-scanner overlap checks.
- Counter and tissue collection settings, sample manifest, estimated single-detector counting queue with delay and physical decay.
- Import planned batch handoff; IDs must be explicitly confirmed as animal/session IDs and isotope, half-life, batch and tracer must match. This does not populate measured injections.
- Measured injection register, residual decay correction and actual body mass.
- Raw counts calibration via known-activity standards or separately validated sensitivity (CPS/Bq). Background subtraction and exact mean physical decay during the count. Local gross and net count-rate checks; no automated dead-time correction.
- PET phantom cross-calibration check using common-reference activity concentration.
- Tissue records: activity at collection, %IA, %IA/g and SUVbw, with explicit aliquot fraction and tissue mass. Negative net estimates are flagged rather than clipped.
- Matched PET ROI to ex vivo sample comparison by subject, tissue and sample ID. PET units Bq/mL, image decay reference, acquisition timestamp, ROI volume and assumed density must be provided. No correction for biological change between imaging and collection; mismatched pairs are flagged.
- Readiness checklist, individual CSV results, study JSON export and printable Markdown protocol draft. JSON is an export, not a project reload function. Data are held in the running session; download the records before closing.

## Timing and calculation conventions

Enter ISO-8601 timestamps including offset, e.g. `2026-12-04T12:30:00+11:00`. The default is Sydney local time; offsets are compared in absolute time. Scheduled timestamps retain the original offset (for a DST change, convert displayed time to local wall time as appropriate). All activity is internally MBq unless labelled Bq; volumes are explicit mL or uL; rates are counts per second, not CPM. Example values are fictional and not recommended experimental or clinical doses.

Physical decay: `A(t) = A0 * 2**(-elapsed_minutes / half_life_minutes)`.
Stock withdrawal: `1000 * target_MBq / stock_concentration_at_use_MBq_per_mL` in uL. Buffer is final volume minus withdrawal. Prep activity is target activity back-corrected to preparation.

Net delivered activity at injection = pre-assay corrected to injection time minus residual corrected to injection time. For counter calibration, subtract background and divide by the mean activity over the counting interval. With decay constant lambda per second, count duration T, the mean/start activity ratio is `(1-exp(-lambda*T))/(lambda*T)`. Tissue activity at collection is obtained by back-correcting the count-start activity. %IA uses the net delivered activity decay-corrected to the same reference time. %IA/g normalises by tissue mass; SUVbw = (%IA/g)*body_mass_g/100. PET %IA/mL is distinct from %IA/g unless density is 1 g/mL.

## Validation status and limitations

`python -m unittest -v test_core.py` runs 16 calculation tests (decay, dilution, infeasibility, transfer bounds, net delivery, timestamp offsets, integrated counts, uptake and invalid inputs). All passed in the development environment; both entry points passed Python compilation. Streamlit was not installed and package installation was unavailable, so real browser rendering and interactive editing have not been tested here. This is a prototype; perform independent validation against calibrated instruments and institutional SOPs before research use.

Rounded isotope defaults are representative, editable physical half-lives rather than a controlled nuclear-data library. Confirm local approved values. Single-exponential parent activity only; daughter ingrowth and equilibrium, mixed isotopes, radionuclidic impurities, radiochemical stability, adsorption, dead space, sterility, radiolysis, radiation protection, uncertainty propagation and absorbed dose are not modelled. The dilution math assumes volumes add and diluent has zero radioactivity. No patient-specific administration or treatment recommendation is made. No DICOM import, automatic segmentation, direct scanner/counter integration, database, authentication or audit trail is implemented. The protocol planner supports a single tracer and batch per project, and longitudinal sessions must use distinct session IDs. The local completeness check does not constitute approval.

## References

- LNHB / Decay Data Evaluation Project: https://www.lnhb.fr/nuclear-data/nuclear-data-table/
- IAEA, Guidance for preclinical studies with radiopharmaceuticals (publication PUB2031): https://www-pub.iaea.org/MTCD/publications/PDF/PUB2031_web.pdf
- IAEA TECDOC-1856: https://www-pub.iaea.org/MTCD/publications/PDF/TE-1856web.pdf
- A Guide to Ex Vivo Biodistribution Studies with Radiotracers in Rodent Models: https://pmc.ncbi.nlm.nih.gov/articles/PMC12804305/
- Accurate molecular imaging of small animals: https://pmc.ncbi.nlm.nih.gov/articles/PMC4642455/
- Guidance for Methods Descriptions Used in Preclinical Imaging Papers: https://doi.org/10.2310/7290.2013.00055
- Nuclear-Based Labeling of Cellular Immunotherapies: https://pmc.ncbi.nlm.nih.gov/articles/PMC11281953/

## v0.2 — Daily imaging planner

The dose-preparation app opens with a new **Daily imaging planner** tab. Enter stock assay details in the sidebar, number of syringes, scanner capacity (1 or up to 3, based on the requested Si78 workflow), acquisition duration, inter-scan gap, first injection delay, uptake time, preparation lead and whether syringes are prepared together or by group. Enter your approved filled syringe volume; the activity target is optional and deliberately has no dose default.

The planner compares both scanner modes automatically. A final partially filled group is allowed. Injections within a group share a nominal timestamp; scan groups repeat every acquisition duration + turnaround gap. First preparation must follow stock assay. Uptake may overlap earlier scans; staffing and animal preparation are not modelled. All-at-once versus per-group preparation changes holding time and the expected preparation assay activity, not the physical withdrawal requirement at a fixed injection target. Check tracer stability and approved expiry separately.

**Capacity model:** at injection time i, stock concentration C_i = C_0 * 2^(-t_i/T_half) in MBq/uL. For a uniform filled activity A, withdrawal is A/C_i. With filled volume V, usable stock U (after reserve), N syringes and fixed extra stock loss L per syringe, the upper bound is min(V * min(C_i), (U - N*L)/sum(1/C_i)), with no positive capacity if losses exhaust U. The minimum withdrawal constraint adds a lower bound A >= min_draw * max(C_i). The minimum starting activity for an entered target is calculated from both final volume and aggregate stock-volume constraints at the fixed entered initial volume. A highly concentrated stock may violate the minimum withdrawal; intermediate dilution is a separate plan. Neither bound is a prescribed activity, a validated detection threshold, or a net delivered activity.

The worksheet includes nominal preparation, injection, scan start/end, filled activity, stock and buffer volume, remaining inventory and review flags. Download the mode comparison or the full worksheet; a separate compatible planned-data handoff is enabled only when the mathematical checks pass. The PET protocol app now preserves supplied scan timing and allows explicitly selected one- or three-subject acquisitions with identical time windows. Collection and counting timings still need to be entered separately.

The new graphics use a high-contrast light theme, teal/purple scanner comparison, amber uptake, blue stock/diluent chart, interactive timeline and decay concentration curve. This version adds Altair to requirements. Run `python -m unittest -v test_core test_daily` for 31 numerical tests. Streamlit and Altair were unavailable in the build environment; browser rendering and interactive workflows have not been tested.


## v0.3 — Measured injection records

The dose preparation app now has an **Injection records** tab immediately after Daily imaging planner.

1. Set the stock isotope, half-life, batch, tracer, and assay date/time in the sidebar. Enter a study/session ID and assay activity unit in Injection records. Start blank or copy the current planner's subject IDs, scan groups, nominal injection times, filled activity targets and filled volumes (planning information only; even a capacity-only or flagged plan is not a measured record).
2. Enter actual pre-assay reading/time, actual injection time, and residual reading/time per mouse. Enter actual weight, delivered volume, operator, calibrator/geometry and deviations as available. Both raw assays use the selected unit. Blank is missing, not zero. Only enter zero residual if actually measured/reported as zero under the local SOP. Use HHMMSS, HH:MM:SS or HH:MM for the register date and UTC offset; use complete ISO 8601 timestamps with offsets across midnight or DST.
3. Press Enter or Tab to commit field or cell edits; results are automatically updated. The saved register holds its own isotope, half-life, unit and batch; sidebar changes do not silently change existing records. Duplicate IDs, invalid time order, missing measurements, and nonpositive net activity are flagged. Use unique mouse/session IDs for repeated administrations.
4. The dashboard reports net syringe delivery at actual injection time, corrected residual fraction, and optional net MBq/kg. These are physical activity measurements, not absorbed dose or proof of systemic administration. For leakage or extravasation, document separately and decide the analysis denominator under the approved protocol.
5. Download **injection_study_records.csv** for all records, including incomplete/flagged rows and raw and corrected readings, or **injection_register.json** to restore and continue later. In both modes, committed field/cell edits update the session register and exports automatically. Six-digit HHMMSS entries (e.g. 120344) are accepted; individual fields reformat on Enter/Tab, bulk cells and results also reformat automatically on commit. Storage is session-based, not a persistent database, so download a JSON backup regularly. The JSON contains the input records and metadata, and recalculates derived results when restored.
6. In the PET & Gamma Counting app, import the planned handoff first, complete subject information, and match study ID, batch, tracer, isotope and half-life. In Measured injections, upload the new measured register CSV. Only calculated records with matching IDs are imported; net activity is independently recalculated from the MBq assays and actual timestamps. Actual body weight and delivered volume are required for that app's downstream quantitative workflow.

Calculation: A_net(t_inj) = A_pre * 2^[-(t_inj - t_pre)/T_half] - A_res * 2^[-(t_inj - t_res)/T_half]. Both terms share the same reference time. A residual measurement performed later is back-corrected, not further decayed.

Validation: run `python -m unittest discover -v` (47 tests including 16 new register tests). Python source compilation passed. Streamlit is not installed in this environment; live UI and upload/download interaction have not been browser-tested. The prototype requires independent local verification before research use.

## v0.4 — Live injection entry and activity reconciliation

Individual entry is the default. Select a mouse (or add a new unique ID), then enter the pre-assay, actual injection and residual assay readings/times. Press Enter or leave the field to commit it. Blank readings are not zero. The corrected pre-assay and residual values appear independently as their required reading and times become available; the net result appears only when all required fields and checks pass. The coloured equation, timeline, residual fraction and study chart share the same calculation engine. In bulk mode, commit each cell with Enter or Tab; the register, results and exports update without a separate Save button. Individual entries are automatically retained in the current Streamlit session, not in a database. Download the CSV and JSON archive before closing the session. CSV field names and JSON archive schema remain compatible with v0.3 and the protocol app.
