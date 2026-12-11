// Draws the world map outline for the deal map pictures: land from Natural Earth 1:110m (world-atlas, public domain),
// the Natural Earth projection from d3-geo, fitted to the area the picture covers.
// Reads {"width", "height", "box": [[lon, lat], [lon, lat]], "points": {"name": [lon, lat]}} on stdin and prints
// {"land": svg path, "grat": svg path, "points": {"name": [x, y]}}. Optional "find": {"name": "Natural Earth name"}
// places a country with no point given at the centre of its outline (Natural Earth 1:50m); one not found is left out
// of "points", so the picture lists it instead of guessing.
// Needs: npm i world-atlas@2 topojson-client d3-geo (run from that folder, or set NODE_PATH to its node_modules).
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
const require = createRequire(process.cwd() + "/");
const { geoNaturalEarth1, geoPath, geoGraticule10 } = require("d3-geo");
const { feature } = require("topojson-client");
const land = feature(require("world-atlas/land-110m.json"), "land");
const ask = JSON.parse(readFileSync(0, "utf8"));
if (ask.find) {
  const { geoCentroid } = require("d3-geo");
  const shapes = feature(require("world-atlas/countries-50m.json"), "countries").features;
  for (const [name, ne] of Object.entries(ask.find)) {
    const f = shapes.find((s) => s.properties.name === ne);
    if (f && !(name in ask.points)) ask.points[name] = geoCentroid(f);
  }
}
const [[w0, s0], [e0, n0]] = ask.box;
const frame = { type: "MultiPoint", coordinates: [[w0, s0], [e0, s0], [w0, n0], [e0, n0], [(w0 + e0) / 2, n0], [(w0 + e0) / 2, s0]] };
const projection = geoNaturalEarth1().fitExtent([[0, 0], [ask.width, ask.height]], frame);
const path = geoPath(projection);
const round = (d) => d.replace(/(\d+\.\d)\d+/g, "$1");
const points = Object.fromEntries(Object.entries(ask.points).map(([k, v]) => [k, projection(v).map((x) => Math.round(x * 10) / 10)]));
process.stdout.write(JSON.stringify({ land: round(path(land)), grat: round(path(geoGraticule10())), points }));
