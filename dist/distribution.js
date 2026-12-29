'use strict';
let rangeIndex;
const seasonMonths=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];

async function showRange(root,b){
 try{
  rangeIndex??=fetch('ranges.json?v=2').then(response=>{
   if(!response.ok)throw Error();
   return response.json();
  }).catch(error=>{rangeIndex=null;throw error});
  const entry=(await rangeIndex)[b.id];
  if(!entry){
   root.textContent='No seasonal range map available for this bird.';
   return;
  }
  root.innerHTML=(entry.parts||[entry]).map(part=>rangeSection(part,b)).join('');
  for(const img of root.querySelectorAll('img'))img.onerror=()=>img.remove();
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
  const url='https://science.ebird.org/en/status-and-trends/species/'+code+'/range-map';
  return `<section>${heading}${map?`<img class="rangeMap" src="ranges/${code}.webp" alt="Seasonal range of ${esc(title)}">`:''}
   <div class="rangeLegend">${seasons.filter(([key,,months])=>months||key==='resident'&&entry.resident)
    .map(([key,name,months])=>`<div class="${key}"><strong>${name}</strong><span>${months}</span></div>`).join('')}</div>
   <div class="rangeSource"><a href="${url}" aria-label="View ${esc(title)} range map on eBird" target="_blank" rel="noopener noreferrer">${icon('map')} View range map on eBird</a>
    <a href="licenses.html#distribution">Sources</a></div></section>`;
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
