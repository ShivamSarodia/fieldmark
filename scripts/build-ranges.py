"""Stage the Fieldmark seasonal index and optional range maps. See MAINTENANCE.md."""
import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import date, timedelta
from functools import cache
import hashlib
from http.client import HTTPException
import json
import math
import os
from pathlib import Path
import tarfile
import time
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import URLError

import numpy as np
import rdata
import shapely
from pyogrio.raw import read

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'build/ranges'
OUT = ROOT / 'build/generated'
API = 'https://st-download.ebird.org/v1'
# Verified spelling and genus changes only. Do not guess when species split.
ALIASES = {'Porphyrio martinicus': 'Porphyrio martinica',
           'Nannus pacificus': 'Troglodytes pacificus',
           'Nannus hiemalis': 'Troglodytes hiemalis'}
# Taxa included in a broader 2023 model. Explicitly credit the original
# model in the interface, including where the common name has not changed.
BROADER = {
    'Numenius hudsonicus': 'Numenius phaeopus',
    'Tringa inornata': 'Tringa semipalmata',
    'Calonectris borealis': 'Calonectris borealis/diomedea',
    'Sula brewsteri': 'Sula leucogaster/brewsteri',
    'Ardea egretta': 'Ardea alba',
    'Vireo swainsoni': 'Vireo gilvus',
    'Cistothorus paludicola': 'Cistothorus palustris',
    'Troglodytes aedon': 'Troglodytes aedon/musculus',
    'Tarsiger cyanurus': 'Tarsiger cyanurus/albocoeruleus',
    'Setophaga aestiva': 'Setophaga petechia',
}
# Fieldmark groups the two leaf warblers, but Cornell models each separately.
PAIR = {'Phylloscopus borealis/examinandus': ['Phylloscopus borealis', 'Phylloscopus examinandus']}
SEASONS = {'breeding': 'b', 'nonbreeding': 'n', 'prebreeding_migration': 'pre',
           'postbreeding_migration': 'post'}
COLORS = {'breeding': '#e17b42', 'nonbreeding': '#488ac1',
          'migration': '#deaf37', 'resident': '#926db6'}


def catalog():
    archive = SOURCE / 'ebirdst.tar.gz'
    if hashlib.sha256(archive.read_bytes()).hexdigest() != 'ab6d9e47c6e3555cfe9fda91e8d8ac46d052caaf53c63532f2b66c0c25927897':
        raise ValueError('Expected the CRAN ebirdst 4.2023.0 source archive')
    with tarfile.open(archive) as package:
        runs = rdata.read_rda(package.extractfile('ebirdst/data/ebirdst_runs.rda'))['ebirdst_runs']
    by_name = {row.scientific_name: row for row in runs.itertuples()
               if row.species_code != 'yebsap-example' and row.status_version_year == 2023}

    def record(row):
        dates = {}
        for season, label in SEASONS.items():
            days = [getattr(row, season + suffix) for suffix in ('_start', '_end')]
            if all(math.isfinite(d) for d in days):
                dates[label] = [(date(1970, 1, 1) + timedelta(days=int(d))).month for d in days]
        return dict(code=row.species_code, dates=dates, resident=bool(row.is_resident))

    for bird in json.loads((ROOT / 'data/fieldmark.json').read_text()):
        name = bird['latin']
        if name in PAIR:
            yield bird['id'], {'parts': [dict(record(by_name[n]), label=by_name[n].common_name)
                                         for n in PAIR[name]]}
            continue
        row = by_name.get(BROADER.get(name, ALIASES.get(name, name)))
        if row is None:
            continue
        entry = record(row)
        if name in BROADER:
            entry['broader'] = row.common_name
        yield bird['id'], entry


def request(endpoint, **params):
    # Never print a request URL. The official API authenticates via the query string.
    params['key'] = os.environ['EBIRDST_KEY']
    for attempt in range(4):
        try:
            with urlopen(API + endpoint + '?' + urlencode(params), timeout=120) as response:
                return response.read()
        except (URLError, HTTPException, TimeoutError, ConnectionError) as error:
            status = getattr(error, 'code', 'network error')
            if status in (400, 401, 403, 404) or attempt == 3:
                raise RuntimeError(f'eBird download failed ({status})') from None
            time.sleep(max(2 ** (attempt+1), 30 if status == 429 else 0))


def package(code):
    return SOURCE / f'{code}_range_smooth_9km_2023.gpkg'


def download(code):
    path = package(code)
    if path.exists():
        return
    obj = f'2023/{code}/ranges/{path.name}'
    data = request('/fetch', objKey=obj)
    if not data.startswith(b'SQLite format 3'):
        raise ValueError(f'{code}: invalid GeoPackage')
    path.with_suffix('.part').write_bytes(data)
    path.with_suffix('.part').replace(path)


def fetch_all(codes):
    pending = [code for code in sorted(set(codes)) if not package(code).exists()]
    print(len(pending), 'missing range files', flush=True)
    if not pending:
        return
    # Confirm the release path once and test the key before starting the batch.
    first = pending[0]
    manifest = json.loads(request('/list-obj/2023/' + first))
    if f'2023/{first}/ranges/{package(first).name}' not in manifest:
        raise ValueError('Unexpected eBird manifest format or release')
    download(first)
    print('First file verified', first, package(first).stat().st_size, flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i, _ in enumerate(pool.map(download, pending[1:]), 2):
            if i % 50 == 0 or i == len(pending):
                print(i, '/', len(pending), 'downloaded', flush=True)


def records(entries):
    return [r for e in entries.values() for r in e.get('parts', [e])]


@cache
def boundaries(name):
    return shapely.get_parts(shapely.from_wkb(read(SOURCE / (name + '.zip'), columns=[])[2]))


def longitude_limits(shapes):
    # Put the map seam in the widest unoccupied longitude gap. This keeps
    # Alaska and the Aleutian Islands together even for trans-Pacific birds.
    bounds = shapely.bounds(shapely.get_parts(shapes))
    bounds = bounds[np.isfinite(bounds[:, 0])]
    spans = bounds[bounds[:, 0].argsort()]
    west, east = spans[0, 0], max(spans[:, 2])
    if east - west > 180:
        right = np.maximum.accumulate(spans[:, 2])
        gaps = spans[1:, 0] - right[:-1]
        if gaps.size and gaps.max() > 360 - (east - west):
            i = gaps.argmax()
            west, east = spans[i + 1, 0], right[i] + 360
    return west, east


def render(path, code, target):
    meta, _, wkb, columns = read(path, layer='range')
    fields = dict(zip(meta['fields'], columns))
    if (meta['crs'] != 'EPSG:4326' or set(fields['species_code']) != {code}
            or set(fields['prediction_year']) != {2023}):
        raise ValueError(f'{code}: unexpected range data')
    shapes = shapely.from_wkb(wkb)
    west, east = longitude_limits(shapes)
    _, south, _, north = shapely.total_bounds(shapes)
    # Equirectangular projection with true scale at the middle latitude.
    cx, cy = (east + west) / 2, (north + south) / 2
    ratio = max(.3, math.cos(math.radians(cy)))
    width = 2400
    span = max(east - west, 5) * ratio
    height = round(width * max(.5, min(.85, max(north - south, 5) / span)))
    sy = .91 * min(width / span, height / max(north - south, 5))
    sx = sy * ratio
    # Limit the viewport to a single copy of the world.
    if width / sx > 360:
        width = round(360 * sx)
    # Integer SVG coordinates keep rounding below a pixel at 5x zoom.
    unit = 5
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width*unit} {height*unit}" '
           f'width="{width//2}" height="{height//2}" fill-rule="evenodd" clip-rule="evenodd">',
           '<rect width="100%" height="100%" fill="#e3f0f2"/>']

    def visible(parts):
        bounds = shapely.bounds(parts)
        for offset in (-360, 0, 360):
            left, right = cx - offset - width/2/sx, cx - offset + width/2/sx
            if left >= 180 or right <= -180:
                continue
            low, high = cy - height/2/sy, cy + height/2/sy
            subset = parts[(bounds[:, 0] <= right) & (bounds[:, 2] >= left)
                           & (bounds[:, 1] <= high) & (bounds[:, 3] >= low)]
            # Simplify at subpixel scale and clip distant geometry before drawing.
            clipped = shapely.clip_by_rect(subset, left-1, low-1, right+1, high+1)
            simplified = shapely.simplify(clipped, .28/sy, preserve_topology=False)
            for part in shapely.get_parts(simplified[~shapely.is_empty(simplified)]):
                yield part, offset

    def path(parts, closed=True):
        # Each ring starts at an absolute point. Encode the remaining vertices
        # as short relative steps to keep the standalone SVG small.
        commands = []
        for part, offset in visible(parts):
            rings = (part.exterior, *part.interiors) if closed else (part,)
            for ring in rings:
                xy = shapely.get_coordinates(ring)
                if closed:
                    xy = xy[:-1]
                xy[:, 0] = unit * (width/2 + sx*(xy[:, 0] + offset - cx))
                xy[:, 1] = unit * (height/2 - sy*(xy[:, 1] - cy))
                points = np.rint(xy).astype(np.int32)
                points[1:] = np.diff(points, axis=0)
                steps = ' '.join(map(str, points[1:].ravel().tolist())).replace(' -', '-')
                commands.append(f'M{points[0, 0]} {points[0, 1]}l{steps}' + ('z' if closed else ''))
        return ''.join(commands)

    for name, color in [('countries', '#f8f6eb'), ('lakes', '#e3f0f2')]:
        svg.append(f'<defs><path id="{name}" d="{path(boundaries(name))}"/></defs>')
        svg.append(f'<use href="#{name}" fill="{color}"/>')

    layers = {}
    for season, shape in zip(fields['season'], shapes):
        key = 'migration' if season.endswith('_migration') else season
        geometry = path(shapely.get_parts(shape))
        if geometry:
            layers.setdefault(key, []).append(geometry)
    if not layers:
        raise ValueError(f'{code}: empty range')

    # Separate migration paths preserve areas visited during both passages.
    for key in ('migration', 'nonbreeding', 'breeding', 'resident'):
        for i, geometry in enumerate(layers.get(key, [])):
            svg.append(f'<defs><path id="{key}{i}" d="{geometry}"/></defs>')
            svg.append(f'<use href="#{key}{i}" fill="{COLORS[key]}"/>')
    resident = 'resident' in layers
    if 'breeding' in layers and 'nonbreeding' in layers:
        # Paint only the shared area purple. Keep both original outlines.
        if shapely.intersects(shapes[fields['season'] == 'breeding'][0],
                              shapes[fields['season'] == 'nonbreeding'][0]):
            resident = True
            svg.append('<clipPath id="overlap"><use href="#nonbreeding0"/></clipPath>')
            svg.append(f'<use href="#breeding0" clip-path="url(#overlap)" fill="{COLORS["resident"]}"/>')

    svg.append('<g fill="none" stroke="#2c4241" stroke-linejoin="round">')
    states = path(boundaries('states'), closed=False)
    if states:
        svg.append(f'<path d="{states}" stroke-opacity=".37" stroke-width="{unit*2}"/>')
    svg.append(f'<use href="#lakes" stroke-opacity=".33" stroke-width="{unit*2}"/>')
    svg.append(f'<use href="#countries" stroke-opacity=".57" stroke-width="{unit*3}"/>')
    svg.append('</g></svg>')
    target.write_text('\n'.join(svg) + '\n')
    return resident


def build_one(code):
    return render(package(code), code, OUT / 'ranges' / (code + '.svg'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--download', action='store_true', help='Fetch missing GeoPackages with EBIRDST_KEY')
    args = parser.parse_args()
    if args.download and not os.getenv('EBIRDST_KEY'):
        parser.error('Set EBIRDST_KEY privately to download from eBird.')
    (OUT / 'ranges').mkdir(parents=True, exist_ok=True)
    entries = dict(catalog())
    if args.download:
        fetch_all(r['code'] for r in records(entries))
    available = [e for e in records(entries) if package(e['code']).exists()]
    with ProcessPoolExecutor(max_workers=3) as pool:
        for entry, resident in zip(available, pool.map(build_one, [e['code'] for e in available])):
            entry.update(resident=resident, map=True)
    (OUT / 'ranges.json').write_text(json.dumps(entries, separators=(',', ':')) + '\n')
    print(len(entries), 'matches,', sum('map' in item for item in records(entries)), 'maps')


if __name__ == '__main__':
    main()
