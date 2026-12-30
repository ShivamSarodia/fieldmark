'use strict';
let rangeIndex;
const seasonMonths=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];

async function showRange(root,b){
 try{
  rangeIndex??=fetch('ranges.json?v=3').then(response=>{
   if(!response.ok)throw Error();
   return response.json();
  }).catch(error=>{rangeIndex=null;throw error});
  const entry=(await rangeIndex)[b.id];
  if(!entry){
   root.textContent='No seasonal range map available for this bird.';
   return;
  }
  root.innerHTML=(entry.parts||[entry]).map(part=>rangeSection(part,b)).join('');
  for(const frame of root.querySelectorAll('.rangeFrame'))enableMapGestures(frame);
 }catch{root.textContent='Range data unavailable. Try again when online.'}
}

function rangeSection(entry,b){
  const {code,dates,map,broader,label}=entry;
  const title=label||broader||b.name;
  const heading=label?`<h3>${esc(label)}</h3>`:broader?
   `<p class="rangeScope">Map and dates cover the broader eBird group <strong>${esc(broader)}</strong> (2023).</p>`:'';
  const period=([a,b])=>a===b?seasonMonths[a-1]:seasonMonths[a-1]+'–'+seasonMonths[b-1];
  const seasons=[
   ['resident','Year-round',''],
   ['breeding','Breeding',dates.b&&period(dates.b)],
   ['migration','Migration',[dates.pre,dates.post].filter(Boolean).map(period).join(' · ')],
   ['nonbreeding','Non-breeding',dates.n&&period(dates.n)]
  ];
  return `<section>${heading}${map?`<div class="rangeFrame" role="group" tabindex="0"
    aria-label="${esc(title)} range map. Pinch or double-tap to zoom, drag to pan. Use plus, minus, arrows and 0 to reset.">
    <img class="rangeMap" draggable="false" src="ranges/${code}.svg" alt="Seasonal range of ${esc(title)}">
   </div>`:''}
   <div class="rangeLegend">${seasons.filter(([key,,months])=>months||key==='resident'&&entry.resident)
    .map(([key,name,months])=>`<div class="${key}"><strong>${name}</strong><span>${months}</span></div>`).join('')}</div>
  </section>`;
}

function enableMapGestures(frame){
 const img=frame.querySelector('img'),pointers=new Map();
 img.onerror=()=>frame.remove();
 // Offsets are fractions of the frame so rotating the phone preserves the view.
 let zoom=1,x=0,y=0,base,tap,lastTap;
 const clamp=(n,min,max)=>Math.max(min,Math.min(n,max));
 function move(scale,left,top){
  zoom=clamp(scale,1,5);
  x=clamp(left,1-zoom,0);
  y=clamp(top,1-zoom,0);
  // Give the SVG a real viewport at the new size. A compositor scale can
  // stretch the old rasterization even when the source is a vector image.
  frame.style.aspectRatio=`${img.naturalWidth} / ${img.naturalHeight}`;
  img.style.width=`${zoom*100}%`;
  img.style.transform=`translate(${100*x/zoom}%,${100*y/zoom}%)`;
  frame.classList.toggle('magnified',zoom>1);
 }
 function gesture(){
  const [a,b=a]=pointers.values(),box=frame.getBoundingClientRect();
  return {u:((a.clientX+b.clientX)/2-box.left)/box.width,
   v:((a.clientY+b.clientY)/2-box.top)/box.height,
   span:Math.max(1,Math.hypot(a.clientX-b.clientX,a.clientY-b.clientY))};
 }
 function rebase(){
  base=pointers.size?{...gesture(),x,y,zoom}:null;
 }
 frame.onpointerdown=e=>{
  if(!img.naturalWidth||e.button!==0||pointers.size>=2)return;
  frame.setPointerCapture(e.pointerId);
  pointers.set(e.pointerId,e);
  tap=pointers.size===1?e:null;
  if(!tap)lastTap=null;
  rebase();
 };
 frame.onpointermove=e=>{
  if(!pointers.has(e.pointerId))return;
  pointers.set(e.pointerId,e);
  if(tap&&Math.hypot(e.clientX-tap.clientX,e.clientY-tap.clientY)>8)tap=null;
  const {u,v,span}=gesture();
  // Anchor the point under the original midpoint as the fingers move apart.
  const scale=clamp(base.zoom*span/base.span,1,5),ratio=scale/base.zoom;
  move(scale,u-(base.u-base.x)*ratio,v-(base.v-base.y)*ratio);
 };
 frame.onpointerup=frame.onpointercancel=frame.onlostpointercapture=e=>{
  if(!pointers.has(e.pointerId))return;
  if(e.type==='pointerup'&&tap&&e.timeStamp-tap.timeStamp<300){
   if(lastTap&&e.timeStamp-lastTap.timeStamp<350&&
      Math.hypot(e.clientX-lastTap.clientX,e.clientY-lastTap.clientY)<32){
    if(zoom>1)move(1,0,0);
    else move(2.5,-1.5*base.u,-1.5*base.v);
    lastTap=null;
   }else lastTap=e;
  }else lastTap=null;
  tap=null;
  pointers.delete(e.pointerId);
  rebase();
 };
 frame.onkeydown=e=>{
  if(!img.naturalWidth||e.ctrlKey||e.metaKey||e.altKey)return;
  const steps={ArrowUp:[0,.15],ArrowDown:[0,-.15],ArrowLeft:[.15,0],ArrowRight:[-.15,0]};
  if(Object.hasOwn(steps,e.key)){
   const [dx,dy]=steps[e.key];
   move(zoom,x+dx,y+dy);
  }else if(['+','=','-','0'].includes(e.key)){
   const scale=e.key==='0'?1:clamp(zoom*(e.key==='-'?1/1.5:1.5),1,5);
   move(scale,.5-(.5-x)*scale/zoom,.5-(.5-y)*scale/zoom);
  }else return;
  e.preventDefault();
 };
}

function showDistribution(viewer,b,year){
 viewer.innerHTML='<div class="distribution"><div class="rangeInfo">Loading range…</div></div>';
 const panel=viewer.firstChild;
 showRange(panel.firstChild,b);
 if(!year)return;
 const chart=document.createElement('section');
 chart.className='yearChart';
 chart.textContent='Estimating local frequency…';
 panel.append(chart);
 year.then(data=>{
  if(!chart.isConnected)return;
  if(!data){chart.textContent='Local frequency unavailable. Reopen this bird to retry.';return}
  const {place,week,percent,year}=data;
  const peak=Math.max(...percent);
  const scale=[.01,.05,.1,.25,.5,1,2,5,10,20,30,40,50,75,100].find(n=>n>=peak);
  chart.innerHTML=`<h2>Local frequency</h2>
   <button data-act="settings">${esc(place)} ${icon('right')}</button>
   <div class="yearReading"><span></span><strong></strong></div>
   <div class="yearPlot">
    <div class="yearBars" aria-hidden="true">${percent.map(value=>`<i style="height:${100*value/scale}%"></i>`).join('')}</div>
    <div class="yearMonths" aria-hidden="true">${seasonMonths.map(m=>`<span>${m}</span>`).join('')}</div>
    <input type="range" min="1" max="48" value="${week}" aria-label="Local checklist frequency by period">
   </div>
   <small>Estimated share of local checklists reporting this bird, from BirdNET.</small>`;
  const slider=chart.querySelector('input'),bars=chart.querySelector('.yearBars').children;
  function select(){
   const i=slider.valueAsNumber-1;
   const month=Math.floor(i/4),end=new Date(year,month+1,0).getDate();
   const label=seasonMonths[month]+' '+['1–7','8–14','15–21','22–'+end][i%4];
   const value=formatFrequency(percent[i])+'%';
   chart.querySelector('.yearReading span').textContent=label;
   chart.querySelector('.yearReading strong').textContent=value;
   slider.setAttribute('aria-valuetext',label+', '+value+' of local checklists');
   for(let j=0;j<48;j++)bars[j].classList.toggle('selected',j===i);
  }
  slider.oninput=select;
  select();
 });
}
