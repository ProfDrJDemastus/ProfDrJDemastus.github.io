// Draws the two base maps for the issuer view and saves them in ../source/map.json.
// Only needed when the shape or extent of a map should change. City positions are
// worked out in build.py, so a new issuer needs only a new row in places.csv.
//
//   npm install world-atlas@2.0.2 topojson-client@3.1.0 topojson-simplify@3.0.3 d3-geo@3.1.1
//   node map.mjs
//
// Shapes: Natural Earth (public domain), through the world-atlas package.
import {createRequire} from 'node:module';
import {readFileSync, writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {dirname, join} from 'node:path';

const require = createRequire(join(process.cwd(), 'x.js'));
const topo = require('topojson-client'), simplify = require('topojson-simplify');
const {geoEqualEarth, geoConicConformal, geoPath, geoArea, geoBounds} = await import(require.resolve('d3-geo'));
const read = name => JSON.parse(readFileSync(require.resolve('world-atlas/' + name)));
const here = dirname(fileURLToPath(import.meta.url));

const round = d => d.replace(/-?\d+\.\d+/g, n => String(Math.round(n * 10) / 10));
const smaller = (t, keep) => { const p = simplify.presimplify(t); return simplify.simplify(p, simplify.quantile(p, keep)); };

// World: all land except Antarctica
const W = 1000, HW = 440;
const land = topo.feature(smaller(read('land-110m.json'), 0.35), 'land');
const parts = (land.type === 'FeatureCollection' ? land.features : [land]).flatMap(f =>
  f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates);
const world = {type: 'MultiPolygon', coordinates: parts.filter(p => Math.max(...p[0].map(c => c[1])) > -58)};
const pw = geoEqualEarth().scale(181).translate([W / 2 - 20, 262]);

// Western Europe: countries with borders
const E = 860, HE = 860;
const names = topo.feature(read('countries-50m.json'), 'countries').features;
const near = f => { const [[a, b], [c, d]] = geoBounds(f); return a < 32 && c > -14 && b < 66 && d > 35; };
const pe = geoConicConformal().parallels([44, 58]).rotate([-6, 0]).center([0, 50.4]).scale(2060).translate([E / 2, HE / 2]);
const countries = smaller(read('countries-50m.json'), 0.1);
const shapes = topo.feature(countries, 'countries').features.filter(near).flatMap(f =>
  (f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates).filter(p =>
    p[0].some(([x, y]) => x > -14 && x < 27 && y > 35 && y < 66)).map(p => ({name: f.properties.name, p})));
const pathW = geoPath(pw), pathE = geoPath(pe.clipExtent([[-20, -20], [E + 20, HE + 20]]));
const europe = {};
for (const {name, p} of shapes) {
  const d = pathE({type: 'Polygon', coordinates: p});
  if (d) europe[name] = (europe[name] || '') + round(d);
}
// where to put a country's cluster of dots: the middle of its largest piece
const middle = (path, shape) => {
  const all = shape.geometry.type === 'Polygon' ? [shape.geometry.coordinates] : shape.geometry.coordinates;
  const main = all.map(p => ({type: 'Polygon', coordinates: p})).sort((a, b) => geoArea(b) - geoArea(a))[0];
  return path.centroid(main).map(v => Math.round(v * 10) / 10);
};
const at = Object.fromEntries(names.filter(f => europe[f.properties.name]).map(f => [f.properties.name, middle(geoPath(pe.clipExtent(null)), f)]));
const SAY = {'United States of America': 'United States', Turkey: 'Türkiye'};
const atWorld = Object.fromEntries(names.filter(f => f.properties.name !== 'Antarctica').map(f => [SAY[f.properties.name] || f.properties.name, middle(geoPath(pw), f)]));
const out = {
  source: 'Natural Earth, through world-atlas 2.0.2',
  world: {w: W, h: HW, scale: 181, x: W / 2 - 20, y: 262, land: round(pathW(world)), at: atWorld},
  europe: {w: E, h: HE, scale: 2060, x: E / 2, y: HE / 2, parallels: [44, 58], lon: 6, lat: 50.4, at, countries: europe}
};
writeFileSync(join(here, '..', 'source', 'map.json'), JSON.stringify(out));
const check = {London: [-0.12574, 51.50853], Geneva: [6.14569, 46.20222], Stockholm: [18.06871, 59.32938], 'New York': [-74.00597, 40.71427]};
console.log('Check against build.py:', JSON.stringify(Object.fromEntries(Object.entries(check).map(([k, c]) => [k, [pw(c), pe(c) || []].map(p => p.map(v => +v.toFixed(2)))]))));
