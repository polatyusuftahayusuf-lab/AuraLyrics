// Night pictograms share a 32-unit cap height. Paths never contain lyric text.
const NightSymbols=(()=>{
  const shapes={
    heart:'<path d="M16 30C13 28 1 20 1 10.8C1 2.4 10-1 16 6C22-1 31 2.4 31 10.8C31 20 19 28 16 30Z"/>',
    user:'<circle cx="16" cy="9" r="7.8"/><path d="M1 28C1 15 31 15 31 28Q31 30 29 30H3Q1 30 1 28"/>',
    brain:'<path d="M11 25Q2 26 1 18Q0 14 4 11Q5 15 9 16Q11 16 11 14Q11 13 9 12C3 9 8 2 14 4C17-1 24 0 26 5Q28 10 22 13Q16 16 17 23Q12 30 6 26Q12 26 13 20L12 18Q10 18 10 21Z"/><path d="M20 24Q18 18 25 15Q31 12 29 5Q37 4 39 11Q44 12 43 19Q42 24 35 25Q31 25 31 22Q34 22 36 20Q38 17 36 16Q35 15 33 18Q27 18 27 24L31 30H24Z"/><path d="M34 27Q40 27 43 23Q44 31 35 31Z"/>',
    sleep:'<path d="M29 21A14.3 14.3 0 1 1 11 3A13.5 13.5 0 0 0 29 21"/><g fill="none" stroke="currentColor" stroke-width="1.85" stroke-linejoin="round" stroke-linecap="round"><path d="M18 11h4l-4 5h4"/><path d="M24 4h5l-5 6h5"/><path d="M18-4h5l-5 6h5"/></g>',
    'x-circle':'<path fill-rule="evenodd" d="M16 1a15 15 0 1 0 0 30 15 15 0 1 0 0-30M9 11l2-2 5 5 5-5 2 2-5 5 5 5-2 2-5-5-5 5-2-2 5-5Z"/>',
    target:'<g fill="none" stroke="currentColor" stroke-width="3.4" stroke-linecap="round"><circle cx="16" cy="16" r="11"/><path d="M16 2v7m0 14v7M2 16h7m14 0h7"/></g>',
    hourglass:'<path fill-rule="evenodd" d="M6 1h20Q28 1 28 3Q28 10 20 16Q28 22 28 29Q28 31 26 31H6Q4 31 4 29Q4 22 12 16Q4 10 4 3Q4 1 6 1ZM8 5Q9 10 16 14Q23 10 24 5Z"/>',
    jewel:'<rect x="4.4" y="4.4" width="23.2" height="23.2" rx="4.8" transform="rotate(45 16 16)"/>',
    lost:'<path d="M7 3L29 25L27 28L4 5ZM12 5C20-4 36 7 25 18ZM5 8Q-1 16 16 31L21 24Z"/>',
    road:'<path d="M8 2H15L14 8H18L17 2H24L32 30H19L18 22H14L13 30H0ZM14 12V18H18V12Z" fill-rule="evenodd"/>',
    moneywings:'<path fill-rule="evenodd" d="M2 5H30Q32 5 32 7V25Q32 27 30 27H2Q0 27 0 25V7Q0 5 2 5M16 9a7 7 0 1 0 0 14 7 7 0 1 0 0-14M3 8v4l4-4ZM29 24v-4l-4 4Z"/>'
  };
  const overrides=new Map();
  function bind(key,words){
    words.split(' ').forEach(word=>overrides.set(word,key));
  }
  bind('user','you your yours yourself sen seni sana senin siz sizi sizin senle seninle sizle sizlerle');
  bind('brain','head mind know knows knew knowing known brain düşünüyorum düşüncem aklım aklımda aklımdan aklında aklından aklına aklıma kafam kafanda kafamda kafa kafanı kafama başım başında biliyorum biliyorsun bilirim bilirsin bilmek');
  bind('sleep','sleep sleeps sleeping slept asleep sleepless uyku uykum uykumu uykun uykusu uykuda uykusuz uykularım uyudum uyudu uyumak uyuyorum uyuyor uyuyorsun uyu');
  bind('hourglass','die died dies dying death ölüm ölürsem ölürüm ölmek öldüm öldü ölüyorum');
  bind('x-circle','losing lose loses kaybediyorum kaybediyor kaybetmek kaybettim kaybettin');
  bind('lost','lost kayıp kayboldu kayboldum kaybolan');
  bind('target','point points target aim hedef hedefim hedefe hedefi nokta noktada noktaya noktası');
  bind('jewel','earring earrings küpe küpeler küpem küpen küpelerim küpelerini');
  bind('lock','gizli hidden locked');
  bind('arrow-up','up yukarı');
  bind('arrow-down','down aşağı');
  bind('clock','now şimdi');
  function resolve(text,entry){
    const token=text.normalize('NFC').replace(/[^\p{L}]/gu,'');
    const key=overrides.get(token.toLocaleLowerCase('tr'))||overrides.get(token.toLowerCase());
    return key?{key}:entry;
  }
  const faces={heart:'❤️',user:'👤',brain:'🧠',sleep:'😴','x-circle':'❌',target:'🎯',hourglass:'⏳',
    jewel:'💎',lost:'📍',road:'🛣️',moneywings:'💸'};
  function art(key){
    if(!Object.hasOwn(shapes,key))return '';
    const view=key==='brain'?'0 0 44 32':key==='hourglass'?'4 0 24 32':'0 0 32 32';
    return '<svg viewBox="'+view+'" fill="currentColor">'+shapes[key]+'</svg>';
  }
  function markup(key){
    if(!Object.hasOwn(shapes,key))return AuraSymbols.markup({key,strong:false});
    return '<span class="word-symbol night-symbol" data-motion="'+AuraSymbols.motion(key)+'" data-glyph="'+key+'" aria-hidden="true">'+art(key)+Noto.image(faces[key])+'</span>';
  }
  return {resolve,markup,art};
})();
