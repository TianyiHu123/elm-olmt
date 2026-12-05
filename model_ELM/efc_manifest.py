"""Strict, one-site member/stage EFC forcing selection for branch ensembles."""

import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from netCDF4 import Dataset, num2date


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def _date(value):
    return f'{value.year:04d}-{value.month:02d}-{value.day:02d}'


def load_efc_manifest(path, expected_sha, root, site, nsamples, selected,
                      stage_windows, require_complete=False):
    """Return plain-Python member mapping after selected-file validation.

    The CSV and selected NetCDF files are read-only. Full population identity
    is checked from the manifest, while file bytes are checked for selected
    members before case creation and again immediately before each launch.
    """
    manifest = Path(path)
    forcing_root = Path(root)
    if (not manifest.is_absolute() or manifest.is_symlink() or
        not forcing_root.is_absolute() or forcing_root.resolve() != forcing_root or
        manifest.resolve() != forcing_root.resolve() / site / 'manifest' / 'forcing_members.csv'):
        raise ValueError('EFC manifest must be the canonical site manifest')
    if sha256(manifest) != expected_sha:
        raise ValueError('EFC manifest SHA-256 mismatch')
    if set(stage_windows) != {'spinup', 'historical'}:
        raise ValueError('EFC manifest requires final-spinup and historical windows')
    rows = {}
    used = set()
    with manifest.open(newline='') as stream:
        reader = csv.DictReader(stream)
        required = {'site','member_id','sample_row','spinup_efc_lignin_file',
                    'historical_efc_lignin_file','spinup_sha256','historical_sha256',
                    'reference_id','reference_sha256','historical_start','historical_end',
                    'historical_end_exclusive','historical_days','spinup_start',
                    'spinup_end','spinup_days'}
        if not required <= set(reader.fieldnames or []):
            raise ValueError('EFC manifest missing required columns')
        for row in reader:
            mid = row['member_id']
            if (row['site'] != site or mid in rows or not mid.startswith('g') or
                len(mid) != 6 or not mid[1:].isdigit() or
                not 1 <= int(mid[1:]) <= int(nsamples) or
                int(row['sample_row']) != int(mid[1:])):
                raise ValueError('EFC site/member/sample row mismatch')
            for stage in ('spinup','historical'):
                p = Path(row[stage+'_efc_lignin_file'])
                start, end = stage_windows[stage]
                expected = forcing_root / site / 'members' / mid / (
                    f'efc_lignin_spinup_{start[:4]}_{end[:4]}.nc' if stage == 'spinup'
                    else f'efc_lignin_historical_{start[:4]}_{end[:4]}.nc')
                if (not p.is_absolute() or p.is_symlink() or p != expected or
                    p.resolve() != expected or str(p) in used or len(str(p)) > 256):
                    raise ValueError('EFC stage/member path is aliased or swapped')
                used.add(str(p))
                if (row[stage+'_start'] != start or row[stage+'_end'] != end or
                    int(row[stage+'_days']) != 365*(int(end[:4])-int(start[:4])+1)):
                    raise ValueError('EFC manifest stage dates conflict with config')
            if row['historical_end_exclusive'] != f'{int(stage_windows["historical"][1][:4])+1:04d}-01-01':
                raise ValueError('EFC historical terminal date mismatch')
            rows[mid] = row
    if require_complete and set(rows) != {f'g{i:05d}' for i in range(1,int(nsamples)+1)}:
        raise ValueError('EFC manifest original population incomplete')
    if not rows or any(f'g{i:05d}' not in rows for i in selected):
        raise ValueError('EFC selected member missing')
    refs = {(r['reference_id'],r['reference_sha256']) for r in rows.values()}
    if len(refs) != 1:
        raise ValueError('EFC reference differs across members')
    ref_path = forcing_root / site / 'manifest' / 'shared_reference.json'
    ref_id, ref_sha = next(iter(refs))
    if ref_path.is_symlink() or sha256(ref_path) != ref_sha:
        raise ValueError('EFC shared reference SHA mismatch')
    reference = json.loads(ref_path.read_text())
    layers = reference['soil_layer']
    if (reference['site'] != site or reference['reference_id'] != ref_id or
        layers != list(range(1,len(layers)+1))):
        raise ValueError('EFC shared reference identity/geometry mismatch')
    for i in selected:
        mid=f'g{i:05d}'
        for stage in ('spinup','historical'):
            verify_efc_file(rows[mid],stage,stage_windows[stage],reference['soil_node_depth_cm'])
    return {mid:{k:str(v) for k,v in row.items()} for mid,row in rows.items()}


def verify_efc_file(row, stage, window, depths):
    path = Path(row[stage+'_efc_lignin_file'])
    if not path.is_file() or path.is_symlink() or sha256(path) != row[stage+'_sha256']:
        raise ValueError('EFC forcing file absent, aliased or SHA mismatch: '+str(path))
    with Dataset(path) as ds:
        time = ds['time']
        if time.calendar != 'noleap' or ds['efc_lignin_scalar'].dimensions != ('time','levdcmp'):
            raise ValueError('EFC calendar/geometry mismatch')
        n = len(time)
        dates = num2date(np.asarray(time[:]),time.units,time.calendar)
        if (n != int(row[stage+'_days']) or len(ds.dimensions['levdcmp']) != len(depths) or
            not np.array_equal(ds['levdcmp'][:],np.arange(1,len(depths)+1)) or
            not np.array_equal(ds['soil_node_depth_cm'][:],depths) or
            _date(dates[0]) != window[0] or _date(dates[-1]) != window[1] or
            any((d.hour,d.minute,d.second)!=(0,0,0) for d in dates) or
            any((dates[j]-dates[j-1]).days != 1 for j in range(1,n)) or
            ds.site != row['site'] or ds.member_id != row['member_id'] or
            int(ds.sample_row) != int(row['sample_row']) or ds.stage != stage or
            ds.reference_id != row['reference_id'] or
            ds.reference_sha256 != row['reference_sha256']):
            raise ValueError('EFC file date/member/stage/reference mismatch')
    return str(path)


def member_sidecar_text(path):
    if len(path) > 256 or "\n" in path or "\r" in path:
        raise ValueError('EFC filename exceeds Fortran reader capacity or contains newline')
    return ("&efc_lignin_inparm\n"
            "  use_efc_lignin = .true.\n"
            "  efc_lignin_file = '" + path.replace("'", "''") + "'\n"
            "/\n")


def verify_member_sidecar(case, member, rundir, write=False):
    """Check retained or newly staged sidecar and immutable input before use."""
    if getattr(case, 'efc_mode', '') != 'member_manifest':
        return
    mid=f'g{int(member):05d}'
    row=case.efc_manifest[mid]
    if row['site'] != case.site or int(row['sample_row']) != int(member):
        raise ValueError('EFC case/member identity mismatch')
    if sha256(case.efc_manifest_path) != case.efc_manifest_sha256:
        raise ValueError('EFC manifest changed after preparation')
    stage=case.efc_stage
    path=Path(row[stage+'_efc_lignin_file'])
    if path.is_symlink() or sha256(path) != row[stage+'_sha256']:
        raise ValueError('EFC forcing changed after preparation: '+str(path))
    expected=member_sidecar_text(str(path))
    sidecar=Path(rundir)/'efc_lignin.nml'
    if write:
        sidecar.write_text(expected)
    if sidecar.read_text() != expected:
        raise ValueError('EFC member sidecar differs from verified stage input: '+str(sidecar))
