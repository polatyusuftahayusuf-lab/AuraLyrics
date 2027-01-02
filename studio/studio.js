// Presentation controls share the engine's state and native bridge.
const Studio = window.studio = (() => {
  const $ = id => document.getElementById(id);
  const body = document.body;
  const tr = (turkish, english) => state.lang === 'en' ? english : turkish;
  const icons = {
    lyrics:'M4 5h16M4 10h12M4 15h7M4 20h6M20 13v5a2.5 2.5 0 1 1-2-2.5h2m0-2.5 2 1',
    disc:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0M6 12a6 6 0 0 1 6-6',
    sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 1v2m0 18v2M1 12h2m18 0h2M4 4l1.5 1.5M18.5 18.5 20 20M4 20l1.5-1.5M18.5 5.5 20 4',
    settings:'M3 6h4m4 0h10M3 12h10m4 0h4M3 18h5m4 0h9M11 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0M12 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
    palette:'M12 22a10 10 0 1 1 10-10c0 4-3 5-6 4-2-.5-3 1-2 3 .8 1.5 0 3-2 3ZM7 10v.5M11 6v.5M16 7v.5M18 11v.5',
    left:'M15 5l-7 7 7 7',right:'M9 5l7 7-7 7',
    expand:'M3 9V4h6m6 0h6v5M3 15v5h6m6 0h6v-5',
    shrink:'M9 4v5H3m18 0h-6V4M3 15h6v5m6 0v-5h6',
    pin:'M15 3l6 6-4 1-4 5 .5 3.5-8-8L9 11l5-4zM9 15l-6 6',
    pause:'M6 5h4v14H6zM14 5h4v14h-4z',play:'M7 4l13 8-13 8z',
    previous:'M5 5v14h1V5zM19 5v14L8 12z',next:'M19 5v14h-1V5zM5 5v14l11-7z'
  };
  function icon(name) {
    const solid = ['play','pause','previous','next'].includes(name);
    return `<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="${solid?'currentColor':'none'}" stroke="currentColor" stroke-width="${solid?1.1:1.85}" stroke-linejoin="round" stroke-linecap="round"><path d="${icons[name]}"/></svg>`;
  }
  document.querySelectorAll('[data-icon]').forEach(b=>b.insertAdjacentHTML('afterbegin',icon(b.dataset.icon)));
  const styles = [
    ['night','Night','#030304','#090307','<b class="nightDemo"><small>2:15</small>my ♥ heart<br>is here</b>'],
    ['zoom','Zoom','#e30074','#0d218e','<b class="zoomDemo"><i>just</i><br>dream</b>'],
    ['kinetic','Visual','#322570','#bf5d96','<b><i>one</i><br><mark>minute</mark> ⏰<br><i>more</i></b>'],
    ['ship','Ship','#0f3046','#347dc6','<b style="text-align:left;rotate:-8deg"><i>lost in</i><br>the city<br><i>tonight</i></b>'],
    ['imessage','Messages','#141e42','#354898','<div><em style="background:#393d54;translate:-12%">Where are you?</em><em style="translate:18%">In the clouds</em></div>'],
    ['record','Vinyl','#220e23','#db5939'],
    ['butter','Butter','#633147','#e9ab66','<b style="font:italic 700 16cqw Georgia">Butter</b>'],
    ['constellation','Constellation','#101742','#6550bd'],
    ['depthstack','Depth','#412572','#d14582','<b><i>under</i><br>water 🌊<br><i>again</i></b>'],
    ['wall','Wall','#253c55','#3caa8c','<b><i>pick it up</i><br>turn it up<br><i>let it go</i></b>'],
    ['cinema','Cinema','#382137','#b26d39','<b style="font-family:Georgia">Moonlight</b>'],
    ['rose','Rose','#4a142b','#a6204c'],
    ['codestyle','Code','#103238','#268279','<b style="font:8cqw monospace">const sky =<br>"blue" ▌</b>'],
    ['silk','Silk','#504063','#9f9ebd','<b style="font:italic 18cqw Georgia">Silk</b>'],
    ['fisheye','Fisheye','#26213f','#6055b6','<b><i>just</i><br>dream<br><i>away</i></b>'],
    ['fisheye_visual','Fisheye +','#363361','#4774bb',`<b><i>just</i><br>dream ${LYRIC_SYMBOLS.moon}<br><i>away</i></b>`],
    ['branches','Branches','#0f3432','#709b44'],
    ['web','Web','#2a043b','#af65ba'],
    ['minimal','Minimal','#202028','#636373','<b style="font-weight:400">Just us.</b>'],
    ['slot','Slot','#59223d','#ce4364','<b><i>let</i> it <i>go</i></b>'],
    ['elastic','Elastic','#20405a','#1f98b9','<b>bo<span style="vertical-align:super">u</span>nce</b>'],
    ['blurwave','Wave','#111c54','#4778bd','<b>Wav<span style="filter:blur(2px)">es</span></b>'],
    ['codestyle_visual','Code +','#34244e','#ae5987',`<b style="font:9cqw monospace">love ${LYRIC_SYMBOLS.heart} ▌</b>`]
  ];
  function graphic(id) {
    const repeat = (n,fn)=>Array.from({length:n},(_,i)=>fn(i)).join('');
    const line = points=>`<polyline points="${points}" stroke="#eeebff" fill="none"/>`;
    let art = '';
    if(id==='record') art = '<circle cx="90" cy="50" r="46" fill="#180c17"/>'+repeat(15,i=>`<circle cx="90" cy="50" r="${15+i*2}" stroke="#ffb69e" stroke-dasharray="1 2" fill="none"/>`)+'<circle cx="90" cy="50" r="12" fill="#f98067"/><circle cx="90" cy="50" r="3"/>';
    if(id==='constellation') {
      const points = [[21,62],[49,36],[78,52],[102,18],[122,64],[151,47],[164,77]];
      art = line(points.join(' '))+line('49,36 102,18 151,47 122,64 78,52')+points.map(([x,y])=>`<circle cx="${x}" cy="${y}" r="3" fill="white" style="filter:drop-shadow(0 0 4px white)"/>`).join('');
    }
    if(id==='rose') art = repeat(12,i=>`<ellipse cx="90" cy="35" rx="17" ry="27" fill="none" transform="rotate(${i*30} 90 50)" stroke="#ffc5d4" stroke-dasharray="2 2"/>`);
    if(id==='branches') art = line('20,83 64,54 115,34 156,9')+line('49,64 54,32 41,17')+line('54,32 78,14')+line('87,45 131,59 157,46')+line('131,59 148,82');
    if(id==='web') art = repeat(8,i=>`<g transform="rotate(${i*45} 90 50)">${line('90,50 90,3')}${repeat(4,j=>line('90,'+(40-j*10)+' '+(97+j*7)+','+(43-j*7)))}</g>`);
    return `<svg viewBox="0 0 180 100">${art}</svg>`;
  }
  const albums=['original','microdots','codestyle','headliner','stitch'];
  const lights=[
    ['Aurora','#58f5d0','#7953ff'],['Sunset','#ff9467','#ff5695'],['Indigo','#518aff','#d498ff'],
    ['Cherry','#ff345f','#ffadac'],['Ice','#9feaff','#f2fbff'],['Lime','#74ffad','#e9ff83']
  ];
  let group='all', lastView='';
  const view=()=>['album','light'].includes(state.mode)?state.mode:'focus';
  function visibleStyles(){
    return styles.filter(([id])=>group==='all'||(group==='pins'?state.pinnedStyles.includes(id):
      group==='scenes'?CANVAS_SCENES.has(id):!CANVAS_SCENES.has(id)));
  }
  function library(){
    const mode=view(), lyric=mode==='focus';
    $('styleName').textContent=styles.find(([key])=>key===state.style)?.[1] || state.style;
    $('styleGroup').textContent=CANVAS_SCENES.has(state.style)?tr('Hareketli sahne','Motion scene'):
       state.style==='imessage'?tr('Mesajlar','Native design'):tr('Kinetik tipografi','Kinetic type');
    const pinned=state.pinnedStyles.includes(state.style);
    $('stagePin').setAttribute('aria-pressed',String(pinned));
    $('stagePin').title=pinned?tr('Sabitlemeyi kaldır','Unpin'):tr('Sabitle','Pin');
    const items=lyric?visibleStyles():mode==='album'?albums.map(id=>[id,id[0].toUpperCase()+id.slice(1)]):lights;
    const title=lyric?tr('Söz stilleri','Lyric styles'):mode==='album'?tr('Kapak stilleri','Cover styles'):tr('Işık paletleri','Light palettes');
    document.querySelector('#library h1').innerHTML=title+'<small>'+items.length+'</small>';
    const filters=lyric?[['all',tr('Tümü','All')],['type',tr('Tipografi','Type')],['scenes',tr('Sahneler','Scenes')],['pins',icon('pin')+tr('Sabitlenenler','Pinned')]]:
      mode==='album'?[['cover',tr('Kapağı büyüt','Expand cover')]]:[['music',tr('Ritim','Beat')],['idle',tr('Yavaş','Slow')],['static',tr('Sabit','Static')],['color',icon('palette')+tr('Özel','Custom')]];
    $('filters').innerHTML=filters.map(([id,label])=>`<button class="${id===(lyric?group:state.rimAnim)?'active':''}" data-filter="${id}">${label}</button>`).join('');
    $('tiles').innerHTML=items.map(([id,name,a,b,content])=>{
      let selected=id===state.style, art=content, label=name;
      if(lyric) art ||=graphic(id);
      if(mode==='album'){
        selected=id===state.coverStyle;
        art=`<img class="art-${id}" alt="">`;
      }
      if(mode==='light'){
        label=id; b=a; a=name;
        selected=!state.autoAlbumColor && state.rimTwoColor && rgbToHex(state.accent)===a.toUpperCase() && rgbToHex(state.accent2)===b.toUpperCase();
        art='<span class="halo"></span>';
      }
      const pinned=state.pinnedStyles.includes(id);
      const pin=lyric?`<button class="pin ${pinned?'on':''}" aria-pressed="${pinned}" title="${pinned?tr('Sabitlemeyi kaldır','Unpin'):tr('Sabitle','Pin')}" data-pin="${id}">${icon('pin')}</button>`:'';
      return `<div class="tile ${selected?'selected':''}"><button class="pick" data-pick="${id}" aria-pressed="${selected}"><span class="thumb" aria-hidden="true" style="--a:${a||'#383453'};--b:${b||'#504375'}">${art}</span><span class="tileLabel">${label}</span></button>${pin}</div>`;
    }).join('')||'<p>'+tr('Bir stili burada görmek için yanındaki raptiyeye tıkla.','Pin a style to see it here.')+'</p>';
    if(mode==='album') document.querySelectorAll('.thumb img').forEach(el=>el.src=$('trackImg').src);
    if(lastView!==mode) $('tiles').scrollTop=0;
    lastView=mode;
  }
  $('filters').onclick=e=>{
    const key=e.target.closest('button')?.dataset.filter;
    if(!key) return;
    if(key==='color') return openSettings('stil','lblColor');
    if(key==='cover') return $('coverArt').click();
    if(view()==='focus') group=key;
    else setRimAnim(key);
    library(); $('tiles').scrollTop=0;
  };
  $('tiles').onclick=e=>{
    const btn=e.target.closest('button');
    if(!btn) return;
    const {pin,pick}=btn.dataset;
    if(pin) {
      state.pinnedStyles=state.pinnedStyles.includes(pin)?state.pinnedStyles.filter(k=>k!==pin):[...state.pinnedStyles,pin];
      renderPinBar();saveSettingsToPython();
    } else if(view()==='album'){
      document.querySelector('[data-cstyle="'+pick+'"]').click();
      if(!body.classList.contains('cover-expanded')) $('coverArt').click();
    } else if(view()==='light'){
      const [,a,b]=lights.find(([k])=>k===pick);
      state.autoAlbumColor=$('chkAutoColor').checked=false;
      state.showRim=$('chkRim').checked=state.rimTwoColor=$('chkTwoColor').checked=true;
      rimLayer.classList.remove('hidden');
      state.accent=hexToRgb(a); state.accent2=hexToRgb(b);
      applyAccentVars();syncRoleInputs();saveSettingsToPython();
    } else applyStyle(pick,true);
    library();
  };
  function step(delta){
    if(view()==='light'){
      const buttons=[...$('tiles').querySelectorAll('.pick')];
      const i=buttons.findIndex(b=>b.getAttribute('aria-pressed')==='true');
      buttons[(Math.max(0,i)+delta+buttons.length)%buttons.length].click();
    }else{
      const pool=visibleStyles().length?visibleStyles():styles;
      const index=pool.findIndex(([id])=>id===state.style);
      applyStyle(pool[(index+delta+pool.length)%pool.length][0],true);
    }
    $('tiles').querySelector('.selected')?.scrollIntoView({block:'nearest'});
  }
  $('stepBack').onclick=()=>step(-1);
  $('stagePin').onclick=()=>$('pinStyleBtn').click();
  $('edgeOnly').onclick=()=>{
    if(!state.showRim) $('chkRim').click();
    expand(true);
    window.startDesktop?.();
  };
  $('stepNext').onclick=()=>step(1);
  function openSettings(tab='genel',target){
    drawer.inert=false;
    drawer.classList.remove('collapsed');
    document.querySelector('[data-tab="'+tab+'"]').click();
    drawer.scrollTop=0;
    if(target) $(target).scrollIntoView({block:'center'});
  }
  function closeSettings(){
    drawer.classList.add('collapsed');
    drawer.inert=true;
  }
  const panel=$('statusPanel');
  function showStatus(open){
    panel.hidden=!open;
    $('source').setAttribute('aria-expanded',String(open));
    if(open) refreshStatus();
  }
  function refreshStatus(){
    const live=state.externalDriven;
    $('statusTrack').textContent=(live?state.player||'Windows':state.demo?tr('Önizleme','Preview'):'Windows')+' · '+state.trackTitle;
    $('statusLines').textContent=state.lyrics.length ? state.lyrics.length+tr(' satır · ',' lines · ')+
      (state.lyrics.some(l=>l.wtimes?.length)?tr('Kelime zamanlı','Word timing'):tr('Satır zamanlı','Line timing')):$('emptyLyrics').textContent;
    const matched=state.lyrics.filter(l=>{
      const {words,icons}=cue(l);
      return state.style==='night'?words.some((word,i)=>NightSymbols.resolve(word,icons[i])):icons.some(Boolean);
    }).length;
    $('statusSymbols').textContent=state.smartIcons ? tr('Simgeli satırlar','Lines with symbols')+'  '+matched+' / '+state.lyrics.length:tr('Simgeler kapalı','Symbols off');
    panel.querySelector('.syncTools').hidden=!live;
    $('offsetQuick').textContent=tr('Senkron ','Offset ')+Number(state.trackOffset||0).toFixed(1)+' s';
  }
  $('symbolQuick').innerHTML=PHOSPHOR['smiley-wink'];
  const symbolMode=$('symbolMode');
  try {
    const saved=localStorage.getItem('aura.symbolMode');
    if(['hybrid','mono','emoji'].includes(saved))symbolMode.value=saved;
  } catch {}
  body.dataset.symbolMode=symbolMode.value;
  symbolMode.onchange=()=>{
    body.dataset.symbolMode=symbolMode.value;
    Noto.refresh();
    try {localStorage.setItem('aura.symbolMode',symbolMode.value)} catch {}
    if(!state.smartIcons)$('chkIcons').click();
  };
  $('symbolQuick').onclick=()=>{
    $('chkIcons').click();
    showToast(state.smartIcons?tr('Kelime simgeleri açık','Symbols on'):tr('Kelime simgeleri kapalı','Symbols off'));
  };
  $('earlier').onclick=()=>{nudgeTrackSync(-.1);refreshStatus()};
  $('later').onclick=()=>{nudgeTrackSync(.1);refreshStatus()};
  $('source').onclick=()=>showStatus(panel.hidden);
  $('openDrawerBtn').onclick=$('openDetails').onclick=()=>{showStatus(false);openSettings()};
  document.addEventListener('pointerdown',e=>{
    if(!panel.hidden && !e.target.closest('#statusPanel,#source'))showStatus(false);
  });
  $('fontQuick').onclick=()=>openSettings('genel','fontSelect');
  $('colorQuick').onclick=()=>openSettings('stil','lblColor');
  $('closeDrawerBtn').onclick=closeSettings;
  document.addEventListener('pointerdown',e=>{
    if(!drawer.inert && !drawer.contains(e.target)) closeSettings();
  });
  $('track').onclick=()=>setMode('album');
  document.querySelectorAll('.media-row [data-media="prev"],.media-row [data-media="next"]').forEach(b=>{
    b.innerHTML=icon(b.dataset.media==='prev'?'previous':'next');
  });
  const sizeRow=$('rngSize').closest('.slider-row');
  $('fontSelect').after(sizeRow);
  for(const id of ['chipTitle','chipMeta','diagnostic']) $(id).style.maxWidth='100%';
  let hideTimer;
  function wake(){
    body.classList.remove('quiet');
    clearTimeout(hideTimer);
    if(!body.classList.contains('studio')) hideTimer=setTimeout(()=>body.classList.add('quiet'),2700);
  }
  document.addEventListener('pointermove',wake);
  document.addEventListener('pointerdown',wake);
  function expand(enabled){
    body.classList.toggle('studio',!enabled);
    if(!enabled)window.stopDesktop?.();
    $('expand').innerHTML=icon(enabled?'shrink':'expand');
    $('expand').title=enabled?tr('Galeriye dön','Back to gallery'):tr('Sahneyi genişlet','Expand stage');
    applyLayout();wake();
  }
  $('expand').onclick=()=>{
    if(state.mode==='transparent') setMode('focus');
    else expand(body.classList.contains('studio'));
  };
  new ResizeObserver(()=>{resizeCanvases();resizeEnv();fitWall();fitStack();fitDepth();fitChat();}).observe(stageEl);
  $('rngSize').addEventListener('input',fitStack);
  function fitLyrics(){
    const line=$('lyricLine');
    if(!body.classList.contains('studio') || !line.offsetHeight)return;
    const scale=Number($('rngSize').value)/100;
    const height=stageEl.clientHeight*(stageEl.clientWidth<=680 ? .35 : .5);
    const factor=Math.min(1,height/(lyricsStage.scrollHeight*scale),.81*stageEl.clientWidth/(line.scrollWidth*scale));
    lyricsStage.style.setProperty('--fit',String(factor));
  }
  new ResizeObserver(fitLyrics).observe($('lyricLine'));
  new ResizeObserver(fitLyrics).observe(stageEl);
  $('rngSize').addEventListener('input',fitLyrics);
  function changeMode(){
    if(state.mode==='transparent') expand(true);
    else if(body.classList.contains('overlay')) expand(false);
    body.classList.toggle('overlay',state.mode==='transparent');
    document.querySelector('.album-stage').inert=state.mode!=='album';
    if(state.mode==='light'&&!state.showRim) $('chkRim').click();
    library();
  }
  const seek=$('seek');
  const spectrum=$('spectrum');
  const pen=spectrum.getContext('2d');
  // Each band influences a different part of the symmetric light preview.
  function drawLight(now){
    const {width:w,height:h}=spectrum;
    const style=getComputedStyle(root);
    const gradient=pen.createLinearGradient(0,0,w,0);
    gradient.addColorStop(0,style.getPropertyValue('--accent'));
    gradient.addColorStop(1,style.getPropertyValue('--accent2'));
    pen.clearRect(0,0,w,h);
    pen.strokeStyle=gradient;
    pen.lineCap='round'; pen.lineWidth=7;
    const still=state.rimAnim==='static'||!state.isPlaying;
    const t=still?0:now/550;
    pen.beginPath();
    for(let i=-53;i<=53;i++){
      const x=Math.abs(i)/53;
      const band=still?0:x<.33?state.bass:x<.66?state.mid:state.treble;
      const amplitude=.26+.5*band+.22*(still?0:state.beat);
      const height=3+138*(1-x*x)*amplitude*(.18+.82*Math.abs(Math.sin(11*x-t)+.32*Math.cos(39*x+t)));
      pen.moveTo(w/2+i*12,h/2-height);
      pen.lineTo(w/2+i*12,h/2+height);
    }
    pen.stroke();
  }
  const fmt=n=>Math.floor(n/60)+':'+String(Math.floor(n%60)).padStart(2,'0');
  let seeking=false, previousPlay, lastStatus='', lastTime=-1;
  function frame(now){
    if(state.mode==='light' && body.classList.contains('studio')) drawLight(now);
    if(previousPlay!==state.isPlaying){
      previousPlay=state.isPlaying;
      for(const b of document.querySelectorAll('[data-media="play_pause"]')){
        b.innerHTML=icon(state.isPlaying?'pause':'play');
        b.title=state.isPlaying?tr('Duraklat','Pause'):tr('Oynat','Play');
      }
    }
    if(now-lastTime<80 && lastTime>=0)return;
    lastTime=now;
    const t=state.duration||0;
    seek.disabled=!t;
    if(!seeking)seek.value=t?Math.round(state.pos/t*1000):0;
    seek.style.setProperty('--played',seek.value/10+'%');
    $('elapsed').textContent=fmt(+seek.value*t/1000);
    $('total').textContent=fmt(t);
    const key=[state.lang,state.externalDriven,state.demo,state.isPlaying,state.trackTitle,state.trackArtist,state.lyrics.length,state.lyricStatus,state.player,state.audioActive].join('|');
    if(lastStatus===key)return;
    lastStatus=key;
    const live=state.externalDriven;
    const status=!live?(state.demo?tr('Önizleme','Preview'):tr('Bekleniyor','Waiting')):
      state.isPlaying?(state.player||tr('Canlı','Live')):tr('Duraklatıldı','Paused');
    $('source').className=live&&state.isPlaying?'live':state.demo&&!live?'':'wait';
    $('source').querySelector('span').textContent=status;
    $('trackName').textContent=$('albumTitle').textContent=$('modTrackTitle').textContent=state.trackTitle;
    $('artistName').textContent=$('albumArtist').textContent=$('modTrackArtist').textContent=state.trackArtist;
    $('chipTitle').textContent=state.trackTitle+' · '+state.trackArtist;
    const empty=!live?tr('Windows’ta bir parça başlat','Play a track in Windows'):
      state.lyricStatus==='loading'?tr('Sözler aranıyor…','Finding lyrics…'):tr('Senkronlu söz bulunamadı','No synced lyrics found');
    body.classList.toggle('no-lyrics',!state.lyrics.length);
    $('emptyLyrics').textContent=state.lyrics.length?'':empty;
    const timing=state.lyrics.some(l=>l.wtimes?.length)?tr('kelime zamanlı','word timing'):tr('satır zamanlı','line timing');
    $('chipMeta').textContent=live?(state.player||'Windows')+' · '+(state.lyrics.length?state.lyrics.length+tr(' satır · ',' lines · ')+timing:empty):tr('Windows medya oturumu bekleniyor','Waiting for a Windows media session');
    $('diagnostic').textContent=live?(state.audioActive?tr('Ses analizi etkin','Audio analysis active'):tr('Ses analizi devre dışı','Audio analysis inactive')):state.demo?tr('Sessiz önizleme','Silent preview'):'';
    $('chkDemo').checked=!live&&state.demo;
    $('chkDemo').disabled=live;
    if(!panel.hidden)refreshStatus();
  }
  function media(cmd,val=0){
    if(state.externalDriven){
      window.pywebview?.api?.media_command(cmd,val);
      return;
    }
    if(!state.demo) return preview(true);
    if(cmd==='play_pause')state.isPlaying=!state.isPlaying;
    if(cmd==='seek_delta'||cmd==='seek'){
      demoElapsed=Math.min(DEMO_DURATION-.01,Math.max(0,val+(cmd==='seek_delta'?demoElapsed:0)));
    }
    if(cmd==='next'||cmd==='prev'){
      const i=state.activeLineIdx+(cmd==='next'?1:-1);
      demoElapsed=DEMO_LINES[(i+DEMO_LINES.length)%DEMO_LINES.length].t;
    }
    state.pos=demoElapsed;
  }
  seek.oninput=()=>{seeking=true};
  seek.onchange=()=>{seeking=false;media('seek',state.duration*seek.value/1000)};
  function cover(src){
    $('performance').style.setProperty('--zoom-art',src?'url("'+src+'")':'none');
    body.classList.toggle('album-light',!!src && state.externalDriven);
    $('trackImg').src=src||'studio/dusk.png';
    for(const img of [$('coverImg'),$('modCoverImg')]){
      if(src)img.src=src;
      else img.removeAttribute('src');
    }
    $('coverArt').classList.toggle('has-img',!!src);
    $('albumBg').style.backgroundImage=src?'url("'+src+'")':'none';
    onCoverArtChanged(src);
    if(view()==='album')library();
  }
  function preview(enabled){
    Object.assign(state,{externalDriven:false,demo:enabled,isPlaying:enabled,trackTitle:enabled?'Mavi Saat':tr('Parça bekleniyor','Waiting for music'),trackArtist:enabled?'Aura Studio':'Windows',pos:0,duration:enabled?DEMO_DURATION:0,trackOffset:0,albumAccent:null,albumAccent2:null,bass:0,mid:0,treble:0,beat:0});
    demoElapsed=0;
    window.auraAPI.setLyrics(enabled?DEMO_LINES:[]);
    body.classList.toggle('preview',enabled);
    body.classList.remove('paused-hidden');
    cover(enabled?'studio/dusk.png':'');
    applyAccentVars();syncRoleInputs();updateSyncReadout();
  }
  $('chkDemo').onchange=e=>preview(e.target.checked);
  $('chkEditLayout').addEventListener('change',e=>{if(e.target.checked)expand(true)});
  $('chkClickThrough').addEventListener('change',e=>{
    if(e.target.checked){expand(true);closeSettings()}
  });
  function language(){
    $('symbolModeLabel').textContent=tr('Simge tarzı','Symbol style');
    Array.from(symbolMode.options).forEach((opt,i)=>opt.textContent=
      tr(['Noto · Sahne','Tek renk','Noto · Orijinal'],['Noto · Scene','Monochrome','Noto · Original'])[i]);
    root.lang=state.lang;
    document.querySelectorAll('[data-en]').forEach(el=>{
      el.dataset.tr ||= el.textContent;
      el.textContent=tr(el.dataset.tr,el.dataset.en);
    });
    document.querySelectorAll('[data-title]').forEach(el=>{
      el.dataset.trTitle ||= el.title;
      el.title=tr(el.dataset.trTitle,el.dataset.title);
    });
    previousPlay=undefined;
    lastStatus='';
    library();
  }
  window.addEventListener('keydown',e=>{
    if(e.key==='Escape'){
      if(!panel.hidden)showStatus(false);
      else if(!drawer.inert)closeSettings();
      else if(state.mode==='transparent') setMode('focus');
      else if(!body.classList.contains('studio')) expand(false);
      return;
    }
    if(e.target.matches('input,select,textarea') || e.altKey || e.ctrlKey || e.metaKey)return;
    if(e.key==='Tab'&&e.target===body){e.preventDefault();drawer.inert?openSettings():closeSettings()}
    if(e.key===' '&&!e.target.closest('button')){e.preventDefault();media('play_pause')}
    if(e.key==='ArrowLeft'||e.key==='ArrowRight')media('seek_delta',e.key==='ArrowLeft'?-15:15);
    if(e.key==='['||e.key===']') nudgeTrackSync(e.key==='['?-.1:.1);
    if(['1','2','3','4'].includes(e.key))setMode(['focus','album','transparent','light'][+e.key-1]);
    if(e.key==='F11' && window.pywebview){e.preventDefault();window.pywebview.api.toggle_fullscreen()}
  });
  changeMode();preview(true);language();frame(performance.now());
  return {library,language,media,preview,cover,frame,changeMode,expand,fitLyrics};
})();
