"""Member-specific, full-component ELM+DATM branch initialization.

The manifest retains original sample-row IDs. The DATM rpointer.atm first
line is a conventional NetCDF placeholder; its second line names the required
stream-state binary.
"""
import csv
import os
import re
import shutil
import subprocess
from pathlib import Path
import numpy as np
from netCDF4 import Dataset, date2num
from cftime import DatetimeNoLeap


_ID = re.compile(r"g[0-9]{5}$")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}$")


def member_numbers(value, nsamples):
    if not value:
        return list(range(1, int(nsamples) + 1))
    if isinstance(value, int):
        value = str(value)
    raw = [x.strip() for x in str(value).split(',')]
    numbers = []
    for item in raw:
        if not _ID.fullmatch(item):
            raise ValueError('selected_members must contain original gNNNNN IDs: '+item)
        n = int(item[1:])
        if n < 1 or n > int(nsamples) or n in numbers:
            raise ValueError('duplicate or out-of-range selected member: '+item)
        numbers.append(n)
    return numbers


def _restart_names(refcase, refdate):
    stamp = refdate + '-00000'
    return (f'{refcase}.elm.r.{stamp}.nc',
            f'{refcase}.cpl.r.{stamp}.nc',
            f'{refcase}.datm.rs1.{stamp}.bin')


def _history_restart_names(refcase, refdate):
    stamp = refdate + '-00000'
    return (f'{refcase}.elm.rh0.{stamp}.nc',
            f'{refcase}.elm.rh1.{stamp}.nc')


def load_branch_manifest(path, refcase, refdate, nsamples, selected):
    if not refcase or not _DATE.fullmatch(str(refdate)):
        raise ValueError('branch refcase and YYYY-MM-DD refdate are required')
    result = {}
    with open(path, newline='') as handle:
        reader = csv.DictReader(handle)
        if not {'member_id', 'restart_dir'} <= set(reader.fieldnames or []):
            raise ValueError('branch manifest requires member_id,restart_dir columns')
        for row in reader:
            mid = row['member_id'].strip()
            if not _ID.fullmatch(mid) or int(mid[1:]) < 1 or int(mid[1:]) > nsamples:
                raise ValueError('invalid original member ID: '+mid)
            if mid in result:
                raise ValueError('duplicate branch member ID: '+mid)
            source = Path(row['restart_dir'].strip())
            if not source.is_absolute() or not source.is_dir():
                raise ValueError('restart_dir must be an existing absolute directory: '+str(source))
            if row.get('refcase') and row['refcase'].strip() != refcase:
                raise ValueError(mid+' has a different refcase')
            if row.get('refdate') and row['refdate'].strip() != refdate:
                raise ValueError(mid+' has a different refdate')
            result[mid] = str(source)
    for n in selected:
        mid = f'g{n:05d}'
        if mid not in result:
            raise ValueError('selected member missing from branch manifest: '+mid)
        source = Path(result[mid])
        for name in _restart_names(refcase, refdate) + _history_restart_names(refcase, refdate):
            file = source / name
            if not file.is_file() or not os.access(file, os.R_OK):
                raise ValueError('required branch restart missing or unreadable: '+str(file))
        for pointer in ('rpointer.lnd', 'rpointer.drv', 'rpointer.atm'):
            file = source / pointer
            if not file.is_file():
                raise ValueError('source pointer missing: '+str(file))
        atm = (source / 'rpointer.atm').read_text().splitlines()
        if len(atm) < 2 or Path(atm[1].strip()).name != _restart_names(refcase, refdate)[2]:
            raise ValueError('DATM stream pointer does not identify '+mid+' terminal state')
        if _restart_names(refcase, refdate)[0] not in (source/'rpointer.lnd').read_text():
            raise ValueError('ELM pointer does not identify '+mid+' terminal state')
        if _restart_names(refcase, refdate)[1] not in (source/'rpointer.drv').read_text():
            raise ValueError('coupler pointer does not identify '+mid+' terminal state')
    return result


def stage_branch_member(case, ens_num, destination):
    mid = f'g{int(ens_num):05d}'
    source = Path(case.branch_manifest[mid])
    dest = Path(destination)
    if source.resolve() == dest.resolve():
        raise ValueError('branch destination is the original source: '+str(dest))
    names = _restart_names(case.branch_refcase, case.branch_refdate)
    stamp = case.branch_refdate+'-00000'
    auxiliary = list(source.glob(case.branch_refcase+'.elm.rh*.'+stamp+'.nc'))
    optional = source / (case.branch_refcase+'.datm.r.'+stamp+'.nc')
    files = [source/n for n in names] + auxiliary + ([optional] if optional.is_file() else [])
    for src in files:
        target = dest / src.name
        if target.exists() or target.is_symlink():
            raise ValueError('refusing to replace staged branch restart: '+str(target))
        shutil.copy2(src, target)
        if target.stat().st_size != src.stat().st_size:
            raise IOError('branch copy size mismatch: '+str(target))
    (dest/'rpointer.lnd').write_text('./'+names[0]+'\n')
    (dest/'rpointer.drv').write_text(names[1]+'\n')
    (dest/'rpointer.atm').write_text(
        case.branch_refcase+'.datm.r.'+stamp+'.nc\n'+names[2]+'\n')
    return [str(dest / src.name) for src in files]


def require_dependent_finidat(case, ens_num):
    mid = f'g{int(ens_num):05d}'
    expected = Path(case.runroot)/'UQ'/case.dependcase/mid/Path(case.finidat).name
    if not expected.is_file() or expected.stat().st_size == 0:
        raise FileNotFoundError('missing dependent member finidat: '+str(expected))
    if case.dependcase not in expected.name or case.finidat_yst+'-01-01-00000' not in expected.name:
        raise ValueError('dependent restart case/date mismatch: '+str(expected))
    return str(expected)


def extract_bounded_history(rundir, casename, variable, hnum, startyear, endyear):
    """Keep exact noleap hourly intervals, including the terminal-boundary file.

    Native variable values, units, full depth coordinates and time bounds stay
    in the per-variable NetCDF. Only a boundary record whose physical interval
    lies outside [startyear-01-01, (endyear+1)-01-01] is excluded.
    """
    directory = Path(rundir)
    files = sorted(directory.glob(f'{casename}.elm.h{hnum}.*.nc'))
    if not files:
        raise FileNotFoundError('no native history files for '+casename)
    chosen = []
    spans = []
    units_seen = None
    for path in files:
        with Dataset(path) as nc:
            if 'time_bounds' not in nc.variables:
                raise ValueError('history lacks physical time_bounds: '+str(path))
            time = nc['time']
            if getattr(time, 'calendar', '').lower() not in ('noleap', '365_day'):
                raise ValueError('history is not noleap: '+str(path))
            units = time.units
            if units_seen is None:
                units_seen = units
            if units != units_seen:
                raise ValueError('history files have differing time epochs')
            lo = float(date2num(DatetimeNoLeap(int(startyear), 1, 1), units, calendar='noleap'))
            hi = float(date2num(DatetimeNoLeap(int(endyear)+1, 1, 1), units, calendar='noleap'))
            bounds = np.asarray(nc['time_bounds'][:], dtype=float)
            if len(bounds) == 0:
                continue
            duration = bounds[:, 1] - bounds[:, 0]
            good = ((bounds[:, 0] >= lo-1e-6) & (bounds[:, 1] <= hi+1e-6)
                    & np.isclose(duration, 1/24, atol=1e-6))
            indices = np.flatnonzero(good)
            if len(indices):
                if not np.array_equal(indices, np.arange(indices[0], indices[-1]+1)):
                    raise ValueError('noncontiguous physical hours in '+str(path))
                chosen.append(path)
                spans.append((len(bounds), int(indices[0]), int(indices[-1]),
                              float(bounds[indices[0], 0]), float(bounds[indices[-1], 1])))
    expected = (int(endyear)-int(startyear)+1)*365*24
    count = sum(last-first+1 for _,first,last,_,_ in spans)
    if count != expected or not spans:
        raise ValueError(f'incomplete hourly coverage for {variable}: {count} of {expected}')
    first_expected = float(date2num(DatetimeNoLeap(int(startyear),1,1), units_seen,calendar='noleap'))
    last_expected = float(date2num(DatetimeNoLeap(int(endyear)+1,1,1), units_seen,calendar='noleap'))
    if not np.isclose(spans[0][3], first_expected, atol=1e-6) or not np.isclose(spans[-1][4], last_expected, atol=1e-6):
        raise ValueError('history interval endpoints disagree with requested dates')
    for prev, next_ in zip(spans, spans[1:]):
        if not np.isclose(prev[4], next_[3], atol=1e-6):
            raise ValueError('gap or overlap between native history files')
    if any(a[2] != a[0]-1 or b[1] != 0 for a,b in zip(spans,spans[1:])):
        raise ValueError('unclassified boundary records inside requested period')
    output = directory/(variable+'.nc')
    if output.exists():
        raise FileExistsError('refusing to replace existing per-variable product: '+str(output))
    raw = directory/(variable+'.all_intervals.nc')
    if raw.exists():
        raise FileExistsError('refusing to replace existing extraction scratch: '+str(raw))
    try:
        subprocess.run(['ncrcat','-O','-v',variable+',time_bounds',
                        *map(str,chosen),str(raw)],check=True,cwd=directory,
                       stdout=subprocess.DEVNULL)
        first = spans[0][1]
        last = sum(s[0] for s in spans[:-1])+spans[-1][2]
        subprocess.run(['ncks','-O','-d',f'time,{first},{last}',str(raw),str(output)],
                       check=True,cwd=directory,stdout=subprocess.DEVNULL)
    finally:
        if raw.exists():
            raw.unlink()
    with Dataset(output) as nc:
        if len(nc.dimensions['time']) != expected:
            raise ValueError('extracted file has wrong physical hour count: '+str(output))
    return str(output)
