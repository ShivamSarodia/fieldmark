"""Stage the Fieldmark seasonal index and optional range maps. See MAINTENANCE.md."""
import argparse
from datetime import date, timedelta
from functools import cache
import hashlib
import json
import math
import os
from pathlib import Path
import tarfile
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import HTTPError, URLError

import rdata
import shapely
from pyogrio.raw import read
from PIL import Image, ImageChops, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'build/ranges'
OUT = ROOT / 'build/generated'
API = 'https://st-download.ebird.org/v1'
# Verified spelling and genus changes only. Do not guess when species split.
ALIASES = {'Porphyrio martinicus': 'Porphyrio martinica',
           'Nannus pacificus': 'Troglodytes pacificus',
           'Nannus hiemalis': 'Troglodytes hiemalis'}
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
    for bird in json.loads((ROOT / 'data/fieldmark.json').read_text()):
        name = bird['latin']
        row = by_name.get(ALIASES.get(name, name))
        if row is None:
            continue
        dates = {}
        for season, label in SEASONS.items():
            days = [getattr(row, season + suffix) for suffix in ('_start', '_end')]
            if all(math.isfinite(d) for d in days):
                dates[label] = [(date(1970, 1, 1) + timedelta(days=int(d))).month for d in days]
        yield bird['id'], dict(code=row.species_code, dates=dates, resident=bool(row.is_resident))


def request(endpoint, **params):
    # Never print a request URL. The official API authenticates via the query string.
    params['key'] = os.environ['EBIRDST_KEY']
    try:
        with urlopen(API + endpoint + '?' + urlencode(params), timeout=120) as response:
            return response.read()
    except (HTTPError, URLError, TimeoutError) as error:
        raise SystemExit(f'eBird download failed ({getattr(error, "code", "network error")}). '
                         'Check EBIRDST_KEY and rerun to resume.') from None


def download(code, path):
    obj = f'2023/{code}/ranges/{path.name}'
    if obj not in json.loads(request('/list-obj/2023/' + code)):
        raise ValueError(f'{code}: expected range file missing from official manifest')
    data = request('/fetch', objKey=obj)
    if not data.startswith(b'SQLite format 3'):
        raise ValueError(f'{code}: invalid GeoPackage')
    path.with_suffix('.part').write_bytes(data)
    path.with_suffix('.part').replace(path)


@cache
def boundaries(name):
    return shapely.get_parts(shapely.from_wkb(read(SOURCE / (name + '.zip'), columns=[])[2]))


def render(path, code, target):
    meta, _, wkb, columns = read(path, layer='range')
    fields = dict(zip(meta['fields'], columns))
    if (meta['crs'] != 'EPSG:4326' or set(fields['species_code']) != {code}
            or set(fields['prediction_year']) != {2023}):
        raise ValueError(f'{code}: unexpected range data')
    shapes = shapely.from_wkb(wkb)
    west, south, east, north = shapely.total_bounds(shapes)
    # Equirectangular projection with true scale at the middle latitude.
    width, height = 2400, 1680
    cx, cy = (east + west) / 2, (north + south) / 2
    ratio = max(.3, math.cos(math.radians(cy)))
    sy = .91 * min(width / (max(east - west, 4) * ratio), height / max(north - south, 4))
    sx = sy * ratio
    extent = shapely.box(cx-width/2/sx, cy-height/2/sy, cx+width/2/sx, cy+height/2/sy)

    def points(line):
        return [(width/2 + sx*(x-cx), height/2 - sy*(y-cy)) for x, y in line.coords]

    def paint(draw, polygons, fill, water):
        for part in polygons:
            draw.polygon(points(part.exterior), fill)
            for hole in part.interiors:
                draw.polygon(points(hole), water)

    def visible(name):
        parts = boundaries(name)
        return parts[shapely.intersects(parts, extent)]

    image = Image.new('RGB', (width, height), '#e3f0f2')
    countries = visible('countries')
    paint(ImageDraw.Draw(image), countries, '#f8f6eb', '#e3f0f2')
    lakes = visible('lakes')
    paint(ImageDraw.Draw(image), lakes, '#e3f0f2', '#f8f6eb')
    masks = {key: Image.new('1', image.size) for key in COLORS}
    for season, shape in zip(fields['season'], shapes):
        key = 'migration' if season.endswith('_migration') else season
        layer = Image.new('1', image.size)
        paint(ImageDraw.Draw(layer), shapely.get_parts(shape), 1, 0)
        masks[key] = ImageChops.logical_or(masks[key], layer)
    # Migration only where seasonal occupancy doesn't take precedence.
    overlap = ImageChops.logical_and(masks['breeding'], masks['nonbreeding'])
    masks['resident'] = ImageChops.logical_or(masks['resident'], overlap)
    for key in ('migration', 'nonbreeding', 'breeding', 'resident'):
        image.paste(COLORS[key], (0, 0, width, height), masks[key])
    draw = ImageDraw.Draw(image, 'RGBA')
    for line in visible('states'):
        draw.line(points(line), (44, 66, 65, 80), width=2)
    for part in lakes:
        draw.line(points(part.exterior), (44, 66, 65, 75), width=2)
    for part in countries:
        draw.line(points(part.exterior), (44, 66, 65, 110), width=2)
    image.resize((1200, 840), Image.Resampling.LANCZOS).save(target, quality=90)
    return bool(masks['resident'].getbbox())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--download', action='store_true', help='Fetch missing GeoPackages with EBIRDST_KEY')
    args = parser.parse_args()
    if args.download and not os.getenv('EBIRDST_KEY'):
        parser.error('Set EBIRDST_KEY privately to download from eBird.')
    (OUT / 'ranges').mkdir(parents=True, exist_ok=True)
    entries = dict(catalog())
    for entry in entries.values():
        code = entry['code']
        path = SOURCE / f'{code}_range_smooth_9km_2023.gpkg'
        if args.download and not path.exists():
            print('Downloading', code, flush=True)
            download(code, path)
        if path.exists():
            entry['resident'] = render(path, code, OUT / 'ranges' / (code + '.webp'))
            entry['map'] = True
    (OUT / 'ranges.json').write_text(json.dumps(entries, separators=(',', ':')) + '\n')
    print(len(entries), 'matches,', sum('map' in item for item in entries.values()), 'maps')


if __name__ == '__main__':
    main()
