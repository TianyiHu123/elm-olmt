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
import tempfile
from pathlib import Path
import numpy as np
from netCDF4 import Dataset, date2num
from cftime import DatetimeNoLeap

# CF time_bounds are float64. One microday is 0.0864 seconds, far below a
# physical hour yet above the roundoff seen in the native day-based files.
TIME_ATOL_DAYS = 1e-6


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


def assert_safe_branch_paths(targets, source_root, protected_roots=(), production_root=None):
    """Reject resolved campaign targets overlapping source or accepted roots."""
    source = Path(source_root).resolve()
    protected = [source] + [Path(p).resolve() for p in protected_roots]
    production = Path(production_root).resolve() if production_root else None
    resolved = [Path(p).resolve() for p in targets]
    if len(set(resolved)) != len(resolved):
        raise ValueError('branch case/build/run targets must be distinct')
    for target in resolved:
        for root in protected:
            if target == root or root in target.parents or target in root.parents:
                raise ValueError('branch target overlaps a protected source/accepted root: '+str(target))
        if production is not None and production not in target.parents:
            raise ValueError('branch target is outside its isolated production root: '+str(target))
    if any(Path(p).absolute() != Path(p).resolve() for p in targets):
        raise ValueError('branch target uses a symlink or path alias')
    return resolved


def load_branch_manifest(path, refcase, refdate, nsamples, selected,
                         source_root=None, site=None, require_complete=False):
    if not refcase or not _DATE.fullmatch(str(refdate)):
        raise ValueError('branch refcase and YYYY-MM-DD refdate are required')
    if bool(source_root) != bool(site):
        raise ValueError('branch source_root and site must be supplied together')
    if site and not refcase.startswith(str(site)+'_'):
        raise ValueError('branch refcase does not match declared site')
    root = Path(source_root).resolve() if source_root else None
    result = {}
    resolved_sources = set()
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
            resolved = source.resolve()
            if resolved in resolved_sources:
                raise ValueError('multiple member IDs share a resolved restart directory: '+str(source))
            resolved_sources.add(resolved)
            if root:
                expected = root/str(site)/'UQ'/refcase/mid
                if source != expected or resolved != expected:
                    raise ValueError(mid+' restart_dir is aliased or is not its declared site/case/member path: '+str(source))
            if row.get('refcase') and row['refcase'].strip() != refcase:
                raise ValueError(mid+' has a different refcase')
            if row.get('refdate') and row['refdate'].strip() != refdate:
                raise ValueError(mid+' has a different refdate')
            result[mid] = str(resolved)
    if require_complete:
        expected_ids = {f'g{n:05d}' for n in range(1,int(nsamples)+1)}
        if set(result) != expected_ids:
            raise ValueError(f'branch production manifest must contain every original row 1..{nsamples}')
    for n in selected:
        mid = f'g{n:05d}'
        if mid not in result:
            raise ValueError('selected member missing from branch manifest: '+mid)
        source = Path(result[mid])
        for name in _restart_names(refcase, refdate) + _history_restart_names(refcase, refdate):
            file = source / name
            if not file.is_file() or file.stat().st_size == 0 or not os.access(file, os.R_OK):
                raise ValueError('required branch restart missing or unreadable: '+str(file))
        for pointer in ('rpointer.lnd', 'rpointer.drv', 'rpointer.atm'):
            file = source / pointer
            if not file.is_file():
                raise ValueError('source pointer missing: '+str(file))
        atm = (source / 'rpointer.atm').read_text().splitlines()
        if len(atm) < 2 or Path(atm[1].strip()).name != _restart_names(refcase, refdate)[2]:
            raise ValueError('DATM stream pointer does not identify '+mid+' terminal state')
        if Path((source/'rpointer.lnd').read_text().strip()).name != _restart_names(refcase, refdate)[0]:
            raise ValueError('ELM pointer does not identify '+mid+' terminal state')
        if Path((source/'rpointer.drv').read_text().strip()).name != _restart_names(refcase, refdate)[1]:
            raise ValueError('coupler pointer does not identify '+mid+' terminal state')
    return result


def stage_branch_member(case, ens_num, destination):
    mid = f'g{int(ens_num):05d}'
    source = Path(case.branch_manifest[mid])
    dest = Path(destination)
    if getattr(case, 'branch_source_root', None):
        assert_safe_branch_paths([dest], case.branch_source_root,
            getattr(case, 'branch_protected_roots', ()),
            production_root=getattr(case, 'branch_production_root', None))
    if source.resolve() == dest.resolve():
        raise ValueError('branch destination is the original source: '+str(dest))
    names = _restart_names(case.branch_refcase, case.branch_refdate)
    stamp = case.branch_refdate+'-00000'
    auxiliary = list(source.glob(case.branch_refcase+'.elm.rh*.'+stamp+'.nc'))
    optional = source / (case.branch_refcase+'.datm.r.'+stamp+'.nc')
    files = [source/n for n in names] + auxiliary + ([optional] if optional.is_file() else [])
    for pointer in ('rpointer.lnd', 'rpointer.drv', 'rpointer.atm'):
        if (dest/pointer).exists() or (dest/pointer).is_symlink():
            raise ValueError('refusing to replace existing branch pointer: '+str(dest/pointer))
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
    if expected.is_symlink() or not expected.is_file() or expected.stat().st_size == 0:
        raise FileNotFoundError('missing dependent member finidat: '+str(expected))
    if case.dependcase not in expected.name or case.finidat_yst+'-01-01-00000' not in expected.name:
        raise ValueError('dependent restart case/date mismatch: '+str(expected))
    try:
        with Dataset(expected) as nc:
            if 'totsomc' not in nc.variables or 'levgrnd' not in nc.dimensions:
                raise ValueError('dependent member finidat lacks required land state: '+str(expected))
    except OSError as exc:
        raise ValueError('dependent member finidat is unreadable: '+str(expected)) from exc
    return str(expected)


def inspect_hourly_intervals(time_values, bounds, units, calendar,
                             startyear, endyear, first_hour=0):
    """Validate selected native noleap hours against the exact physical grid.

    Return indices lying in the requested interval and the next grid index.
    A zero-duration initialization record at a window boundary is excluded.
    Native float32 end timestamps are compared with the float32 conversion of
    the float64 upper bound, rather than an impossible microday tolerance.
    """
    if str(calendar).lower() not in ('noleap', '365_day'):
        raise ValueError('hourly history must use the noleap calendar')
    if not str(units).lower().startswith(('days since ', 'hours since ', 'seconds since ')):
        raise ValueError('unsupported CF time units: '+str(units))
    times = np.ma.filled(np.ma.asarray(time_values), np.nan)
    limits = np.ma.filled(np.ma.asarray(bounds, dtype=float), np.nan)
    if limits.ndim != 2 or limits.shape[1] != 2 or len(times) != len(limits):
        raise ValueError('time/time_bounds shape mismatch')
    if not np.isfinite(limits).all() or not np.isfinite(times).all():
        raise ValueError('nonfinite time or time_bounds')
    origin = float(date2num(DatetimeNoLeap(int(startyear), 1, 1), units, calendar='noleap'))
    finish = float(date2num(DatetimeNoLeap(int(endyear)+1, 1, 1), units, calendar='noleap'))
    # Use the exact CF-unit conversion. Subtracting two large day offsets to
    # derive one hour introduces ~5e-12 day error, which accumulates beyond the
    # fixed 1e-6-day physical-grid tolerance over a 50-year history tape.
    unit_kind = str(units).lower().split(' since ', 1)[0]
    hour = {'days': 1.0 / 24.0, 'hours': 1.0, 'seconds': 3600.0}[unit_kind]
    atol = TIME_ATOL_DAYS * 24 * hour
    lower, upper = limits[:, 0], limits[:, 1]
    inside = (lower >= origin-atol) & (upper <= finish+atol)
    boundary = (inside & (np.abs(upper-lower) <= atol) &
                ((np.abs(lower-origin) <= atol) | (np.abs(lower-finish) <= atol)))
    selected = np.flatnonzero(inside & ~boundary)
    if np.any(inside & ~boundary & (upper <= lower)):
        raise ValueError('nonpositive physical history interval')
    if len(selected):
        if not np.array_equal(selected, np.arange(selected[0], selected[-1]+1)):
            raise ValueError('unexpected record inside selected hourly window')
        if np.any(np.abs((upper-lower)[selected]-hour) > atol):
            raise ValueError('non-hourly physical history interval')
        expected_lower = origin + (first_hour + np.arange(len(selected))) * hour
        if (np.any(np.abs(lower[selected]-expected_lower) > atol) or
                np.any(np.abs(upper[selected]-(expected_lower+hour)) > atol)):
            raise ValueError('hourly history has a shift, gap, duplicate, or overlap')
        if not np.array_equal(times[selected], upper[selected].astype(times.dtype)):
            raise ValueError('native time is not the rounded interval end')
    # An interval that straddles either requested boundary is not a harmless
    # extra record and cannot be omitted by filename or index selection.
    if np.any(((lower < origin-atol) & (upper > origin+atol)) |
              ((lower < finish-atol) & (upper > finish+atol))):
        raise ValueError('history interval crosses requested window boundary')
    return selected, first_hour + len(selected)


def validate_hourly_product(nc, variable, startyear, endyear):
    """Validate a complete per-variable file without loading its data field."""
    if variable not in nc.variables or 'time' not in nc.variables or 'time_bounds' not in nc.variables:
        raise ValueError('per-variable product lacks variable/time/time_bounds: '+variable)
    time = nc['time']
    bounds = np.ma.filled(nc['time_bounds'][:], np.nan)
    indices, count = inspect_hourly_intervals(time[:], bounds, time.units,
                                              time.calendar, startyear, endyear)
    expected = (int(endyear)-int(startyear)+1)*365*24
    if count != expected or not np.array_equal(indices, np.arange(len(bounds))):
        raise ValueError(f'incomplete or extra physical hours for {variable}: {count}/{expected}')
    if nc[variable].shape[0] != expected:
        raise ValueError('variable time dimension differs from physical hours: '+variable)
    return bounds


def validate_existing_product(path, source, variable, startyear, endyear):
    """Check an existing derived view against its unchanged native tape."""
    with Dataset(source) as native, Dataset(path) as product:
        validate_hourly_product(product, variable, startyear, endyear)
        for attribute in ('case', 'source_id', 'Surface_dataset',
                          'PFT_physiological_constants_dataset'):
            if getattr(product, attribute, None) != getattr(native, attribute, None):
                raise ValueError('product/native provenance mismatch: '+attribute)
        for name in (variable, 'time'):
            a, b = product[name], native[name]
            if (a.dimensions != b.dimensions or
                getattr(a, 'units', None) != getattr(b, 'units', None) or
                getattr(a, 'cell_methods', None) != getattr(b, 'cell_methods', None)):
                raise ValueError('product/native variable metadata mismatch: '+name)
        if product['time'].calendar != native['time'].calendar:
            raise ValueError('product/native calendar mismatch')
        if 'levgrnd' in native[variable].dimensions:
            if 'levgrnd' not in product.variables or not np.array_equal(
                    product['levgrnd'][:], native['levgrnd'][:]):
                raise ValueError('product/native levgrnd mismatch')
    return str(path)


def extract_bounded_history(rundir, casename, variable, hnum, startyear, endyear,
                            existing='error'):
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
    calendar_seen = None
    count = 0
    for path in files:
        with Dataset(path) as nc:
            if variable not in nc.variables or 'time' not in nc.variables or 'time_bounds' not in nc.variables:
                raise ValueError('history lacks variable or physical time: '+str(path))
            time = nc['time']
            units = time.units
            if units_seen is None:
                units_seen = units
                calendar_seen = time.calendar
            if units != units_seen or time.calendar != calendar_seen:
                raise ValueError('history files have differing time epoch/calendar')
            bounds = np.ma.filled(nc['time_bounds'][:], np.nan)
            indices, next_count = inspect_hourly_intervals(time[:], bounds, units,
                    time.calendar, startyear, endyear, first_hour=count)
            if len(indices):
                chosen.append(path)
                spans.append((len(bounds), int(indices[0]), int(indices[-1])))
                count = next_count
    expected = (int(endyear)-int(startyear)+1)*365*24
    if count != expected or not spans:
        raise ValueError(f'incomplete hourly coverage for {variable}: {count} of {expected}')
    if any(a[2] != a[0]-1 or b[1] != 0 for a,b in zip(spans,spans[1:])):
        raise ValueError('unclassified boundary records inside requested period')
    output = directory/(variable+'.nc')
    if output.exists():
        if existing == 'reuse_or_repair':
            try:
                return validate_existing_product(output, chosen[0], variable,
                                                 startyear, endyear)
            except (OSError, RuntimeError, ValueError) as exc:
                print('Regenerating invalid per-variable product '+str(output)+': '+str(exc))
        elif existing == 'error':
            raise FileExistsError('refusing to replace existing per-variable product: '+str(output))
        else:
            raise ValueError('unsupported existing-product policy: '+str(existing))
    elif existing not in ('error', 'reuse_or_repair'):
        raise ValueError('unsupported existing-product policy: '+str(existing))
    raw_handle, raw_name = tempfile.mkstemp(prefix='.'+variable+'.',suffix='.raw.nc',dir=directory)
    out_handle, out_name = tempfile.mkstemp(prefix='.'+variable+'.',suffix='.new.nc',dir=directory)
    os.close(raw_handle); os.close(out_handle)
    raw, temporary = Path(raw_name), Path(out_name)
    try:
        subprocess.run(['ncrcat','-O','-v',variable+',time_bounds',
                        *map(str,chosen),str(raw)],check=True,cwd=directory,
                       stdout=subprocess.DEVNULL)
        first = spans[0][1]
        last = sum(s[0] for s in spans[:-1])+spans[-1][2]
        subprocess.run(['ncks','-O','-d',f'time,{first},{last}',str(raw),str(temporary)],
                       check=True,cwd=directory,stdout=subprocess.DEVNULL)
        validate_existing_product(temporary, chosen[0], variable, startyear, endyear)
        os.replace(temporary, output)
    finally:
        if raw.exists():
            raw.unlink()
        if temporary.exists():
            temporary.unlink()
    return str(output)
