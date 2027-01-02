// The playback clock drives both views. No queued timers survive a seek.
const PerformanceView=(()=>{
  const stage=document.getElementById('performance');
  const box=document.getElementById('phrases');
  const clockEl=document.getElementById('performanceClock');
  const title=document.getElementById('performanceTitle');
  const reduce=matchMedia('(prefers-reduced-motion: reduce)');
  let last=null;
  function clear(){
    box.replaceChildren();
    last=null;
  }
  function clock(now){
    const locale=state.lang==='tr'?'tr-TR':'en-US';
    clockEl.firstElementChild.textContent=now.toLocaleDateString(locale,{weekday:'short',month:'short',day:'numeric'});
    clockEl.lastElementChild.textContent=document.getElementById('clockTime').textContent;
  }
  function rows(idx,wi,zoom){
    const data=cue(state.lyrics[idx]);
    const previous=idx?cue(state.lyrics[idx-1]).words:[];
    if(zoom){
      return previous.concat(data.words.slice(0,wi+1)).slice(-3).map(text=>[{text}]);
    }
    const groups=[];
    let row=[],width=0;
    for(let i=0;i<=wi;i++){
      const text=data.words[i];
      const symbol=NightSymbols.resolve(text,data.icons[i]);
      const cost=text.length+(symbol&&state.smartIcons?2:0)+1;
      if(row.length && (width+cost>17||row.length>=4||/[.!?,;:]$/.test(row.at(-1).text))){
        groups.push(row);row=[];width=0;
      }
      const icon=state.smartIcons && symbol && !row.some(w=>w.icon?.key===symbol.key)?symbol:null;
      row.push({text,icon});width+=cost;
    }
    return [...groups,row].slice(-2);
  }
  function fit(){
    if(!box.clientWidth)return;
    for(const row of box.children){
      row.style.fontSize='';
      const ratio=box.clientWidth/row.offsetWidth;
      if(ratio<1)row.style.fontSize=parseFloat(getComputedStyle(row).fontSize)*ratio*.98+'px';
    }
  }
  function show(idx,wi){
    const line=state.lyrics[idx];
    const words=cue(line).words;
    if(!words.length||wi<0){clear();return}
    wi=Math.min(wi,words.length-1);
    const zoom=state.style==='zoom';
    const groups=rows(idx,wi,zoom);
    const now=performance.now();
    const sequential=last && last.lines===state.lyrics && ((last.idx===idx&&last.wi+1===wi)||
       (last.idx+1===idx&&wi===0&&last.end));
    const animate=state.isPlaying&&!reduce.matches&&(sequential||!last);
    const duration=sequential?Math.min(350,Math.max(115,(now-last.now)*.82)):240;
    const old=Array.from(box.children,r=>({text:r.textContent,x:r.offsetLeft,y:r.offsetTop+r.offsetHeight/2,size:parseFloat(getComputedStyle(r).fontSize)}));
    last={lines:state.lyrics,idx,wi,now,end:wi===words.length-1};
    title.textContent=[state.trackTitle,state.trackArtist].filter(Boolean).join(' · ');
    box.replaceChildren();
    groups.forEach((group,n)=>{
      const row=document.createElement('div');
      row.className='phrase';
      row.dataset.age=groups.length-1-n;
      for(const word of group){
        const unit=document.createElement('span');
        unit.className='spoken';
        if(word.icon) unit.insertAdjacentHTML('beforeend',NightSymbols.markup(word.icon.key));
        unit.append(document.createTextNode(word.text));
        row.append(unit);
      }
      box.append(row);
    });
    fit();
    AuraSymbols.animate(box.lastElementChild?.lastElementChild?.querySelector('.word-symbol'));
    if(!animate)return;
    const options={duration,easing:'cubic-bezier(.17,.78,.24,1)'};
    for(const row of box.children){
      const age=Number(row.dataset.age);
      if(age){
        const prior=old.findLast(r=>r.text===row.textContent);
        if(prior) {
          const dy=prior.y-row.offsetTop-row.offsetHeight/2;
          const scale=prior.size/parseFloat(getComputedStyle(row).fontSize);
          row.animate([{transform:'translateY('+dy+'px) scale('+scale+')',opacity:1},{transform:'none'}],options);
        }
      }else if(zoom){
        row.animate([{transform:'translateY(55%) scale(1.48)',filter:'blur(.09em)',opacity:.16},
          {transform:'translateY(-2%) scale(.98)',filter:'blur(0)',opacity:1,offset:.78},{transform:'none'}],options);
      }else{
        const dx=(old.at(-1)?.x||0)-row.offsetLeft;
        if(row.children.length>1&&sequential)row.animate([{transform:'translateX('+dx+'px)'},{transform:'none'}],options);
        row.lastElementChild.animate([{transform:'perspective(5em) rotateY(-56deg) translateX(.32em)',opacity:.12,filter:'blur(.09em)'},
          {transform:'none',opacity:1,filter:'blur(0)'}],options);
      }
    }
  }
  new ResizeObserver(fit).observe(stage);
  document.getElementById('rngSize').addEventListener('input',fit);
  return {clear,clock,show};
})();
