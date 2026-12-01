// Run the delivered route card JavaScript against small DOM and Leaflet adapters.
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const root = path.resolve(__dirname, '../..');
const warning = 'Chưa đủ dữ liệu ngập trên toàn tuyến để xác nhận an toàn.';
const terrain = 'Chưa có dữ liệu cao độ cho đoạn này.';
const failures = [];
function check(name, condition, observed) {
  console.log(JSON.stringify({ name, pass: Boolean(condition), observed }));
  if (!condition) failures.push(name);
}
function element() {
  return {
    hidden: false, style: {}, dataset: {}, textContent: '', children: [],
    classList: { add() {}, remove() {}, toggle() {} },
    append(...items) { this.children.push(...items); },
    replaceChildren() { this.children = []; }, addEventListener() {},
  };
}
async function test() {
  const base = process.argv[2];
  const load = async (url, filename) => base
    ? (await fetch(base + url)).text() : fs.readFileSync(path.join(root, filename), 'utf8');
  const html = await load('/', 'smartroute_demo.html');
  const script = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].at(-1)[1];
  const elements = new Map();
  const doc = {
    getElementById(id) { if (!elements.has(id)) elements.set(id, element()); return elements.get(id); },
    createElement: element, querySelectorAll() {return [];}, addEventListener() {},
  };
  const leaflet = {addTo() {return this;}, on() {return this;}, once() {return this;}, setLatLng() {},
    removeLayer() {}, clearLayers() {}, hasLayer() {return false;},
    setView(center,zoom) {this.center=center; this.zoom=zoom; return this;}, invalidateSize() {}};
  const tileLayers = [];
  const L = {map:()=>leaflet,control:{zoom:()=>leaflet},tileLayer:(url)=>{
    const events = new Map();
    const layer = {url, events, addTo() {return this;}, on(name, callback) {
      events.set(name, callback); return this;
    }, once(name, callback) {return this.on(name, callback);}};
    tileLayers.push(layer);
    return layer;
  },canvas:()=>leaflet,
    layerGroup:()=>leaflet,divIcon:()=>leaflet,marker:()=>leaflet};
  const ctx = vm.createContext({document:doc, L, URLSearchParams, location:{protocol:'http:'},
    setTimeout, clearTimeout, addEventListener() {},
    fetch: async () => ({ok:true, json:async()=>({map_center:[10.79,106.7],map_zoom:12})}),
  });
  ctx.window=ctx;
  vm.runInContext(script,ctx);
  // Run the real initializer; Leaflet painting and unrelated controls are outside these unit tests.
  vm.runInContext('addRoadBackground = initStreetSegmentsDropdown = updateSummaryText = initSpeech = initFabInteractions = () => {}; initMap()',ctx);
  await new Promise(resolve => setImmediate(resolve));
  check('shipped root uses server area camera',leaflet.zoom===12 && leaflet.center[0]===10.79,
        {center:leaflet.center,zoom:leaflet.zoom});
  for (let i = 0; i < 3; i++) tileLayers[0].events.get('tileerror')?.();
  check('shipped root uses a backup when raster tiles fail',
        tileLayers.some(layer => layer.url.includes('tile.openstreetmap.org')),
        tileLayers.map(layer => layer.url));
  const data = {flood_coverage:{status:'PARTIAL',mapped_edges:1,total_edges:3,message_vi:warning},
    status:'DEGRADED_DATA', coords:[[10.8,106.7],[10.81,106.72]], etaMinutes:8, distKm:'1.2',
    eta_minutes:8, distance_m:1200, snapA:1,snapB:2, engine:'astar_offline',
    details:{base_drive_s:100,signal_s:0,signal_count:0,max_depth_cm:0,water_delay_s:0,
    underpasses:[],terrain_edges:0,edge_count:3}, m5Safety:{alert_level:'NONE',threat_status:'NO_DATA'}};
  ctx.sample=data;ctx.marker=leaflet;
  vm.runInContext('currentRouteList=[sample]; startMarker=endMarker=marker; selectActiveRoute(0)',ctx);
  const metrics = doc.getElementById('routeMetrics').children.map(n=>n.textContent).join(' | ');
  const notice = ['routingNotice','degradedNotice'].map(id=>doc.getElementById(id))
    .filter(el=>!el.hidden).map(el=>el.textContent).join(' ');
  check('shipped root qualifies the selected route',notice.includes(warning),notice);
  check('shipped root qualifies depth and terrain',metrics.includes(terrain) && !metrics.includes('0 cm') &&
    !metrics.includes('An toàn ·') && !metrics.includes('Buffer >'),metrics);
  data.details.max_depth_cm=24;
  vm.runInContext('showRouteDetails(sample)',ctx);
  check('mapped positive depth is preserved',doc.getElementById('routeMetrics').children.some(n=>String(n.textContent).includes('24 cm')));
  Object.assign(data.details,{terrain_edges:1,terrain_min_m:2,terrain_max_m:3});
  vm.runInContext('showRouteDetails(sample)',ctx);
  const mixedTerrain=doc.getElementById('routeMetrics').children.map(n=>n.textContent).join(' | ');
  check('partial terrain keeps range and identifies missing samples',mixedTerrain.includes('1/3') && mixedTerrain.includes(terrain),mixedTerrain);
  const fileRequests=[];
  ctx.location.protocol='file:';
  ctx.fetch=async(url)=>{ fileRequests.push(url); return {ok:false}; };
  doc.getElementById('originSelect').value=doc.getElementById('destSelect').value='map';
  doc.getElementById('departureDateInput').value='2026-11-21';
  doc.getElementById('departureTimeInput').value='17:30';
  await vm.runInContext("mapPoints.origin={lat:10.8016,lon:106.7115}; mapPoints.dest={lat:10.73594,lon:106.70603}; executeRouting({skipFloodMap:true})",ctx);
  const outside = doc.getElementById('routingNotice').textContent;
  check('local routing explains out-of-pilot destination',outside.includes('Bình Thạnh') && /ngoại tuyến|offline/i.test(outside),outside);
  check('standalone does not fetch nonexistent file API URLs',fileRequests.length===0,fileRequests);
  ctx.location.protocol='http:';
  ctx.fetch=async()=>({ok:true,json:async()=>({articles:[],feeds_checked:0,raw_entries_scanned:0})});
  await vm.runInContext('loadRssNews()',ctx);
  const rss=doc.getElementById('rssNewsList').textContent || doc.getElementById('rssNewsList').innerHTML;
  check('offline RSS reports that no feeds were checked',rss.includes('Chưa quét') && !rss.includes('4 nguồn'),rss);
  const shared = await load('/static/js/map_core.js','web/static/js/map_core.js');
  vm.runInContext(shared,ctx);
  const card = element();
  ctx.SmartRouteMap.createController('map').renderBreakdownCard(card,data);
  const text=card.innerHTML.replace(/<[^>]+>/g,' ').replace(/\s+/g,' ');
  check('legacy and dev cards qualify partial coverage',text.includes(warning) && text.includes(terrain) && text.includes('24 cm'),text);
  const dev = await load('/static/js/dev_workbench.js','web/static/js/dev_workbench.js');
  const inspector = dev.match(/<label>([^<]+)<\/label><strong>\$\{info\.graph_nodes/);
  check('Dev inspector labels both routing graphs accurately',
        inspector?.[1] === 'Đồ thị định tuyến', inspector?.[1]);
  process.exitCode = failures.length ? 1 : 0;
}
test().catch(error=>{console.error(error);process.exitCode=2;});
