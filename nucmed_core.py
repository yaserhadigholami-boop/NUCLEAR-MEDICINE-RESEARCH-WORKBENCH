"""Research planning mathematics. Activity MBq, volume mL or uL as explicitly named."""
from datetime import datetime, timedelta
from math import exp, expm1, log, isfinite, sqrt
from zoneinfo import ZoneInfo

# Rounded representative physical half-lives, in minutes. Verify against local SOP.
ISOTOPES = {
    'F-18': (109.77, 'PET'), 'Ga-68': (67.71, 'PET'), 'C-11': (20.39, 'PET'),
    'N-13': (9.97, 'PET'), 'O-15': (2.04, 'PET'), 'Rb-82': (1.27, 'PET'),
    'Cu-62': (9.74, 'PET'), 'Cu-64': (12.70*60, 'PET / therapy research'),
    'Zr-89': (78.4*60, 'PET'), 'I-124': (100.2*60, 'PET'),
    'Sc-44': (3.97*60, 'PET'), 'Mn-52': (5.59*1440, 'PET'),
    'Tc-99m': (6.01*60, 'SPECT'), 'I-123': (13.22*60, 'SPECT'),
    'In-111': (67.32*60, 'SPECT'), 'Ga-67': (3.2613*1440, 'SPECT'),
    'Tl-201': (3.042*1440, 'SPECT'), 'Lu-177': (6.644*1440, 'Therapy'),
    'I-131': (8.02*1440, 'Therapy'), 'Y-90': (64.1*60, 'Therapy'),
    'Cu-67': (61.83*60, 'Therapy'), 'Sm-153': (46.5*60, 'Therapy'),
    'Re-188': (17.0*60, 'Therapy'), 'Ac-225': (9.92*1440, 'Parent only'),
    'Ra-223': (11.43*1440, 'Parent only'), 'Pb-212': (10.64*60, 'Parent only'),
    'Bi-213': (45.6, 'Parent only'), 'At-211': (7.2*60, 'Parent only'),
    'Na-22': (2.602*365.25*1440, 'Calibration'),
    'Ge-68': (270.95*1440, 'Parent only / calibration'),
}
ACTIVITY = {'Bq': 1e-6, 'kBq': .001, 'MBq': 1., 'GBq': 1000., 'uCi': .037, 'mCi': 37.}

def number(x, name='value', positive=False, nonnegative=False):
    x = float(x)
    if not isfinite(x) or (positive and x <= 0) or (nonnegative and x < 0):
        raise ValueError(f'Invalid {name}: {x}')
    return x

def timestamp(s):
    t = datetime.fromisoformat(str(s).strip().replace('Z', '+00:00'))
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError('Use ISO date/time with UTC offset, e.g. 2026-12-04T12:30+11:00')
    return t

def now_text():
    return datetime.now(ZoneInfo('Australia/Sydney')).isoformat(timespec='minutes')

def minutes(a, b):
    # Difference in absolute time, even across DST.
    return (timestamp(b).timestamp() - timestamp(a).timestamp()) / 60

def add_minutes(a, m):
    t = timestamp(a)
    return datetime.fromtimestamp(t.timestamp()+float(m)*60, t.tzinfo).isoformat(timespec='seconds')

def decay(activity, elapsed_min, half_min):
    return number(activity, 'activity', nonnegative=True)*exp(-log(2)*number(elapsed_min)/number(half_min, 'half-life', positive=True))

def at(activity, old, new, half_min):
    return decay(activity, minutes(old,new), half_min)

def dose_plan(stock_mbq, stock_ml, half_min, prep_min, target_min, target_mbq, final_ul, min_ul=0, waste_ul=0):
    stock_mbq = number(stock_mbq, 'stock activity', positive=True)
    stock_ml = number(stock_ml, 'stock volume', positive=True)
    prep_min = number(prep_min, 'prep delay', nonnegative=True)
    target_min = number(target_min, 'use delay', nonnegative=True)
    target_mbq = number(target_mbq, 'target activity', positive=True)
    final_ul = number(final_ul, 'final volume', positive=True)
    waste_ul = number(waste_ul, 'extra stock loss', nonnegative=True)
    min_ul = number(min_ul, 'minimum withdrawal', nonnegative=True)
    if target_min < prep_min: raise ValueError('Use time precedes preparation')
    c_prep = decay(stock_mbq/stock_ml, prep_min, half_min)
    c_use = decay(stock_mbq/stock_ml, target_min, half_min)
    draw = target_mbq/c_use*1000
    issues = []
    if draw > final_ul + 1e-9: issues.append('Stock too dilute for requested final volume')
    if draw < min_ul: issues.append('Withdrawal below validated minimum; consider intermediate dilution')
    if draw+waste_ul > stock_ml*1000+1e-9: issues.append('Insufficient initial stock volume')
    return {'stock_uL':draw,'buffer_uL':final_ul-draw,'prep_MBq':target_mbq*exp(log(2)*(target_min-prep_min)/half_min),
            'use_MBq':target_mbq,'final_uL':final_ul,'use_MBq_mL':target_mbq/(final_ul/1000),
            'stock_prep_MBq_mL':c_prep,'stock_use_MBq_mL':c_use,'stock_consumed_uL':draw+waste_ul,
            'issues':'; '.join(issues)}

def net_injected(pre_mbq, pre_time, post_mbq, post_time, injection_time, half_min):
    if minutes(pre_time,injection_time)<0 or minutes(injection_time,post_time)<0:
        raise ValueError('Expected pre-assay <= injection <= residual assay')
    net = at(pre_mbq,pre_time,injection_time,half_min)-at(post_mbq,post_time,injection_time,half_min)
    if net <= 0: raise ValueError('Net delivered activity must be positive')
    return net

def mean_decay_factor(duration_s, half_min):
    x = log(2)*number(duration_s,'count duration',positive=True)/(60*number(half_min,'half-life',positive=True))
    return -expm1(-x)/x

def net_cps(counts, duration_s, bg_cps):
    return number(counts,'gross counts',nonnegative=True)/number(duration_s,'duration',positive=True)-number(bg_cps,'background CPS',nonnegative=True)

def standard_sensitivity(activity_mbq, assay_time, count_start, counts, duration_s, bg_cps, half_min):
    a = at(number(activity_mbq,positive=True),assay_time,count_start,half_min)*1e6
    r = net_cps(counts,duration_s,bg_cps)
    if r <= 0: raise ValueError('Standard net count rate must be positive')
    return r/(a*mean_decay_factor(duration_s,half_min))

def sample_activity(counts,duration_s,bg_cps,sensitivity,count_start,reference,half_min):
    # signed background-subtracted estimates are retained, not clipped
    r = net_cps(counts,duration_s,bg_cps)
    bq = r/(number(sensitivity,'sensitivity',positive=True)*mean_decay_factor(duration_s,half_min))
    return bq*exp(-log(2)*minutes(count_start,reference)/half_min)

def uptake(activity_bq, injected_mbq_at_inj, injection_time, reference, half_min, mass_g, body_g):
    inj = at(number(injected_mbq_at_inj,positive=True),injection_time,reference,half_min)*1e6
    pct = 100*number(activity_bq)/inj
    mass = number(mass_g,'mass',positive=True)
    return pct,pct/mass,pct/mass*number(body_g,'body mass',positive=True)/100
