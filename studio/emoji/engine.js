// All recognition is whole-token. Generate constrained inflections once rather
// than guessing stems by chopping arbitrary suffixes from live lyrics.
(() => {
  const data = globalThis.AuraEmojiLanguage;
  const dictionary = new Map();
  const vowel = /[aeıioöuüâ]$/;
  const hard = /[fstkçşhp]$/;
  const entries = text => text.split(/\s+/).filter(Boolean);
  const lastVowel = word => word.match(/[aeıioöuüâ](?=[^aeıioöuüâ]*$)/)?.[0];
  const high = word => ({a:'ı',ı:'ı',e:'i',i:'i',o:'u',u:'u',ö:'ü',ü:'ü','â':'i'})[lastVowel(word)];
  const low = word => /[ıu]/.test(high(word)) ? 'a' : 'e';
  const stop = word => hard.test(word) ? 't' : 'd';
  const weak=new Set(['arrow-right','arrow-down','arrow-up','arrow-bend-left-up','hand-waving','person-simple-walk','chat-circle-dots','ear','user','users','paint-brush','arrows-clockwise','map-pin']);
  function add(word,key,strong=!weak.has(key)){
    dictionary.set(word,{key,strong});
  }
  function noun(root,stem,harmony,key) {
    const a=low(harmony), i=high(harmony), v=vowel.test(root);
    const direct=stem+(v?'y':'');
    const locative=stop(root)+a;
    for(const w of [root,direct+i,direct+a,root+locative,root+locative+'n',
      root+locative+'ki',stem+(v?'n':'')+i+'n',root+(v?'y':'')+'l'+a,
      stem+(v?'y':'')+i+'m',root+'s'+i+'n']) add(w,key);
    const base=stem+(v?'':i);
    const possessives=[base+'m',base+'n',base+'m'+i+'z',base+'n'+i+'z',stem+(v?'s':'')+i];
    for(const [j,w] of possessives.entries()){
      const third=j===4, x=w+(third?'n':'');
      for(const suffix of [i,a,'d'+a,'d'+a+'n','d'+a+'ki',i+'n']) add(x+suffix,key);
      add(w,key);
      add(w+'s'+i+'n',key);
      add(w+(third?'y':'')+'l'+a,key);
    }
  }
  for(const [key,values] of Object.entries(data.nouns)){
    for(const spec of entries(values)){
      const [root,stem=root]=spec.replace('!','').split(':');
      const h=spec.endsWith('!')?'e':root;
      noun(root,stem,h,key);
      const plural=root+'l'+low(h)+'r';
      noun(plural,plural,plural,key);
    }
  }

  const negatives=new Set();
  for(const [key,values] of Object.entries(data.verbs)){
    for(const spec of entries(values)){
      const [root,aorist,soft=root]=spec.split(':');
      const a=low(root),i=high(root),past=stop(root)+i;
      const pres=soft.replace(/[ae]$/,'');
      const progressive=pres+(vowel.test(pres)?'':high(pres))+'yor';
      const put=w=>add(w,key,!weak.has(key));
      const future=soft+(vowel.test(root)?'y':'')+a+'c'+a;
      for(const [stem,emit] of [[future,put],[root+'m'+a+'y'+a+'c'+a,w=>negatives.add(w)]]){
        const h=high(stem);
        for(const ending of ['k','ks'+h+'n','ks'+h+'n'+h+'z','kl'+a+'r','ğ'+h+'m','ğ'+h+'z']) emit(stem+ending);
      }
      for(const suffix of ['m','z','n']) put(soft+(vowel.test(root)?'y':'')+a+'c'+a+suffix);
      for(const suffix of ['m','n','k','n'+i+'z','l'+a+'r']) put(root+'s'+a+suffix);
      put(root); put(root+'m'+a+'k'); put(soft+(vowel.test(root)?'y':'')+i+'nc'+a);
      for(const s of ['', 'm','n','k','n'+i+'z','l'+a+'r']) {
        put(root+past+s);
        negatives.add(root+'m'+a+'d'+i+s);
      }
      for(const base of [progressive,aorist,root+'m'+i+'ş']){
        const h=high(base);
        for(const s of ['','s'+h+'n',h+'m',h+'z','s'+h+'n'+h+'z','l'+low(base)+'r']) put(base+s);
      }
      for(const s of ['','m','n','sun','z']) put(progressive.slice(0,-1)+s);
      for(const s of ['','um','sun','uz','sunuz','lar']) negatives.add(root+'m'+i+'yor'+s);
      for(const s of ['','m','z','zs'+i+'n','y'+i+'z','zl'+a+'r']) negatives.add(root+'m'+a+s);
    }
  }
  for(const [k,forms] of Object.entries(data.words)){
    for(const word of entries(forms))add(word,k,!weak.has(k));
  }
  // Prefer explicit vocabulary over collisions in generated forms.
  const normalize=w=>String(w??'').normalize('NFC').replace(/[^\p{L}\p{N}]/gu,'');
  const ignore=new Set(entries('an a the on in of to is was as by it be at and or for me my so we can her he you us i am no not never ben sen o biz siz onlar bi bir bu şu ne de da ve ama ya ki daha gibi bana sana beni seni var yok senin benim mi mı mu mü ile onu ona hep çok hiç değil sadece işte şimdi her diye yine hala sonra önce birini gerek içine iyi güzelim'));
  const ambiguous={
    'gül': [['rose',/^(kırmızı|çiçek|diken|buket|bahçe|pembe|soldu|kokusu|beyaz|dalı|demet|getir|kopar|saksı|ver$|verdi|verir|vermiş)/],['smile',/^(bana|biraz|hadi|gül|yüzüme|yeter|mutlu|sen|kahkaha|ağla)/]],
    'yüz': [['person-simple-swim',/^(suya|suda|deniz|denizde|havuz|kıyı)/],['smile',/^(gülen|güzel|göz|ayna)/]],
    'yaz': [['pen',/^(mektu[pb]|mesaj|kalem|k[aâ]ğı[td]|şiir|şarkı|adımı)/],['sun',/^(güneş|sıcak|mevsim|tatil|deniz|kış|bu$|geçen)/],['pen',/^bana$/]],
    'ay': [['calendar',/^(geçen|gelecek|her|üç|iki|son|bu|önce|sonra)$/],['moon',/^(yıldız|gök|parla|gece|ışığ|hilal|dolunay)/]],
    'kar': [['snow',/^(beyaz|kış|yağ|soğuk|buz)/]],
    'an': [['alarm',/^(bir|son|şu|bu|her)$/]],
    'can': [['heart',/^(dostum|yoldaşım|verdim|verdi|canan|yakar)$/]],
    'bir': [],
    'fall': [['leaf',/^(autumn|leaves|season)$/],['heart',/^love$/],['arrow-down',/^(down|apart)$/]],
    'leaves': [['leaf',/^(tree|autumn|green|fall|brown|wind)$/]],
    'ring': [['phone',/^(phone|call|bell)$/],['ring',/^(diamond|wedding|gold|finger)$/]],
    'rock': [['music',/^(roll|guitar|band|music)$/],['mountains',/^(stone|mountain)$/]]
  };
  const neg=/^(no|not|never|dont|wont|didnt|doesnt|cant|cannot|isnt|arent|without|neither|hiç)$/;
  // Last resort: attach one symbol to a meaningful phrase, never to filler alone.
  const phrases=[
    ['broken',/^(keşke|ah|sensiz)$/, /^(olsaydın|kalsaydın|gelseydin|dönseydin|olsan|burada|yanımda)$/],
    ['trophy',/^(başardım|başardık|kazandım|kazandık|yaptık|yendik)$/, /^(sonunda|nihayet|yine|birlikte|biz)$/],
    ['sparkles',/^(olacak|olsun|düzelecek|geçecek)$/, /^(elbet|belki|umarım|inşallah|yakında)$/],
    ['question',/^(neden|niye|nasıl|nerede)$/, /^(böyle|bilmiyorum|oldu|kaldın|yaptın)$/],
    ['dizzy',/^(karambol|karmaşa|kaos)$/, /^(karakolluk|ortalık|tam|düştük|içinde|herkes)$/],
    ['shush',/^(boşver|boşverdim)$/, /^(artık|gitsin|zaten)$/],
    ['trophy',/^(won|made|succeeded)$/, /^(finally|together)$/],
    ['broken',/^(here|there)$/, /^(wish|alone|lonely)$/]
  ];
  function analyze(words){
    const raw=words.map(normalize);
    const tokens=raw.map(w=>w.toLocaleLowerCase('tr-TR'));
    const legacy=typeof WORD_ICON_MAP==='undefined'?{}:WORD_ICON_MAP;
    const forms=typeof ICON_FORMS==='undefined'?{}:ICON_FORMS;
    const result=tokens.map((word,index)=>{
      const en=raw[index].toLowerCase();
      if(!word || negatives.has(word) || neg.test(tokens[index-1]) || /^(değil|yok)$/.test(tokens[index+1])) return null;
      const special=ambiguous[word]??ambiguous[en];
      if(Array.isArray(special)){
        const nearby=tokens.slice(Math.max(0,index-2),index).concat(tokens.slice(index+1,index+3));
        for(const [key,re] of special) if(nearby.some(w=>re.test(w)))return {key,strong:true,context:true};
        return null;
      }
      if(ignore.has(word)||ignore.has(en)) return null;
      for(const token of [word,en]){
        const key=forms[token]||legacy[token];
        if(typeof key==='string')return {key,strong:!weak.has(key)};
        if(dictionary.has(token))return {...dictionary.get(token)};
      }
      return null;
    });
    // Preserve the timing of both words in separately written Turkish compounds.
    for(let i=0;i<tokens.length;i++){
      if(/^gözyaş(?:ı|lar)/.test(tokens[i]))result[i]={key:'cry',strong:true};
      if(tokens[i]==='göz' && /^yaş(?:ı|lar|ım|ın)/.test(tokens[i+1]||'') && result[i]){
        result[i+1]={key:'cry',strong:true};
      }
    }
    if(!result.some(Boolean) && !tokens.some(w=>neg.test(w)||negatives.has(w)||/^(değil|yok)$/.test(w))){
      for(const [key,anchor,clue] of phrases){
        const i=tokens.findIndex(w=>anchor.test(w));
        if(i<0 || !tokens.some(w=>clue.test(w)))continue;
        result[i]={key,strong:false,context:true};
        break;
      }
    }
    return result;
  }
  globalThis.AuraEmoji={analyze,formCount:dictionary.size};
})();
