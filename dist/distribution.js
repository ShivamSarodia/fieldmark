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
  for(const frame of root.querySelectorAll('.rangeFrame'))loadRangeMap(frame);
 }catch{root.textContent='Range data unavailable. Try again when online.'}
}

function rangeSection(entry,b){
  const {code,dates,map,broader,label}=entry;
  const title=label||broader||b.name;
  const heading=label?`<h3>${esc(label)}</h3>`:broader?
   `<p class="rangeScope">Map and dates cover the broader eBird group <strong>${esc(broader)}</strong> (2023).</p>`:'';
  const seasons=[
   ['resident','Year-round',entry.resident?[[1,12]]:[]],
   ['breeding','Breeding',[dates.b].filter(Boolean)],
   ['migration','Migration',[dates.pre,dates.post].filter(Boolean)],
   ['nonbreeding','Non-breeding',[dates.n].filter(Boolean)]
  ];
  return `<section>${heading}${map?`<div class="rangeView">
    <div class="rangeFrame" data-src="ranges/${code}.svg" role="group" tabindex="0"
     aria-label="${esc(title)} range map. Pinch or double-tap to zoom, drag to pan. Use plus, minus, arrows and 0 to reset."></div>
    <button class="rangeExpand" aria-label="Expand range map" hidden>${icon('expand')}</button>
    <dialog class="rangeZoom" aria-label="${esc(title)} range map">
     <button aria-label="Close expanded map">${icon('close')}</button>
    </dialog>
   </div>`:''}
   <div class="rangeLegend">${seasons.filter(([,,dates])=>dates.length).map(seasonBand).join('')}</div>
  </section>`;
}

function seasonBand([key,name,dates]){
 const period=([a,b])=>a===b?seasonMonths[a-1]:seasonMonths[a-1]+'–'+seasonMonths[b-1];
 // Split a season crossing New Year at the ends of the January–December axis.
 const spans=dates.flatMap(([a,b])=>a<=b?[[a,b]]:[[a,12],[1,b]]);
 return `<button class="${key}" disabled>
  <strong>${name}</strong><span>${key==='resident'?'':dates.map(period).join(' · ')}</span>
  <i class="seasonTrack" aria-hidden="true">${spans.map(([a,b])=>
   `<i style="grid-column:${a}/${b+1}"></i>`).join('')}</i>
 </button>`;
}

function enableRangeControls(frame,svg,width,height){
 const view=frame.parentElement,expand=view.querySelector('.rangeExpand'),dialog=view.querySelector('dialog');
 // Move the same map into the dialog so zoom, pan and highlighted season survive.
 view.style.aspectRatio=width+'/'+height;
 frame.style.setProperty('--fitWidth',100*width/height+'dvh');
 expand.hidden=false;
 expand.onclick=()=>{
  dialog.prepend(frame);
  dialog.showModal();
 };
 dialog.querySelector('button').onclick=()=>dialog.close();
 dialog.onclose=()=>view.prepend(frame);

 const keys=view.nextElementSibling.querySelectorAll('button');
 if(keys.length<2)return;
 for(const key of keys){
  key.disabled=false;
  key.setAttribute('aria-pressed','false');
  key.onclick=()=>{
   const selected=key.getAttribute('aria-pressed')==='false'?key:null;
   for(const item of keys)item.setAttribute('aria-pressed',item===selected);
   for(const layer of svg.querySelectorAll('use[fill]')){
    // The clipped breeding/non-breeding overlap is the year-round layer.
    const season=layer.hasAttribute('clip-path')?'resident':layer.getAttribute('href').slice(1).replace(/\d+$/,'');
    if(season==='countries'||season==='lakes')continue;
    layer.style.opacity=selected&&!selected.classList.contains(season) ? .12 : 1;
   }
  };
 }
}

async function loadRangeMap(frame){
 try{
  const response=await fetch(frame.dataset.src);
  if(!response.ok)throw Error();
  const svg=new DOMParser().parseFromString(await response.text(),'image/svg+xml').documentElement;
  if(!(svg instanceof SVGSVGElement))throw Error();
  const {width,height}=svg.viewBox.baseVal;
  // The ocean must cover the original map even as the viewBox shrinks.
  const ocean=svg.querySelector('rect');
  ocean.setAttribute('width',width);
  ocean.setAttribute('height',height);
  frame.style.aspectRatio=width+'/'+height;
  svg.setAttribute('class','rangeMap');
  svg.setAttribute('aria-hidden','true');
  svg.style.cssText='display:block;width:100%;height:100%;pointer-events:none';
  // Isolate path and clip IDs when a profile has two maps.
  frame.attachShadow({mode:'open'}).append(svg);
  enableMapGestures(frame,svg,width,height);
  enableRangeControls(frame,svg,width,height);
 }catch{frame.textContent='Range map unavailable. Try again when online.'}
}

function enableMapGestures(frame,svg,width,height){
 const maxZoom=30,pointers=new Map();
 const borders=Array.from(svg.querySelectorAll('[stroke-width]'),el=>[el,+el.getAttribute('stroke-width')]);
 // Offsets are fractions of the frame so rotating the phone preserves the view.
 let zoom=1,x=0,y=0,base,tap,lastTap;
 const clamp=(n,min,max)=>Math.max(min,Math.min(n,max));
 function move(scale,left,top){
  // Keep borders legible without letting them obscure a small range.
  if(scale!==zoom){
   for(const [el,weight] of borders)el.setAttribute('stroke-width',weight*Math.min(1,3/scale));
  }
  zoom=scale;
  x=clamp(left,1-zoom,0);
  y=clamp(top,1-zoom,0);
  // Redraw the visible region in a fixed-size SVG, even at full zoom.
  svg.setAttribute('viewBox',[-x*width/zoom,-y*height/zoom,width/zoom,height/zoom].join(' '));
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
  if(e.button!==0||pointers.size>=2)return;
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
  const scale=clamp(base.zoom*span/base.span,1,maxZoom),ratio=scale/base.zoom;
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
  if(e.ctrlKey||e.metaKey||e.altKey)return;
  const steps={ArrowUp:[0,.15],ArrowDown:[0,-.15],ArrowLeft:[.15,0],ArrowRight:[-.15,0]};
  if(Object.hasOwn(steps,e.key)){
   const [dx,dy]=steps[e.key];
   move(zoom,x+dx,y+dy);
  }else if(['+','=','-','0'].includes(e.key)){
   const scale=e.key==='0'?1:clamp(zoom*(e.key==='-'?1/1.5:1.5),1,maxZoom);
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
  const {week,percent,year}=data;
  const peak=Math.max(...percent);
  const scale=[.01,.05,.1,.25,.5,1,2,5,10,20,30,40,50,75,100].find(n=>n>=peak);
  chart.innerHTML=`<div class="yearReading"><span></span><strong></strong></div>
   <div class="yearPlot">
    <div class="yearBars" aria-hidden="true">${percent.map(value=>`<i style="height:${100*value/scale}%"></i>`).join('')}</div>
    <div class="yearMonths" aria-hidden="true">${seasonMonths.map(m=>`<span>${m}</span>`).join('')}</div>
    <input type="range" min="1" max="48" value="${week}" aria-label="Local checklist frequency by period">
   </div>`;
  const slider=chart.querySelector('input'),bars=chart.querySelector('.yearBars').children;
  function select(){
   const i=slider.valueAsNumber-1;
   panel.style.setProperty('--period',100*(i+.5)/48+'%');
   const month=Math.floor(i/4),end=new Date(year,month+1,0).getDate();
   chart.querySelectorAll('.yearMonths span').forEach((el,j)=>el.classList.toggle('selected',j===month));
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
