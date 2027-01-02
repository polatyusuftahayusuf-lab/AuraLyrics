(() => {
  'use strict';
  const groups = new Map();
  function define(names, motion, colors) {
    for (const name of names.split(' ')) groups.set(name,{motion, colors});
  }
  const pink = ['#ffdbeb','#ff5186','#ee1647'];
  const gold = ['#ffffc7','#ffd53c','#ff861a'];
  const blue = ['#afffff','#42dfff','#4485ff'];
  const violet = ['#c6ffff','#bb8bff','#ff5ecd'];
  define('heart pinkheart twohearts sparkheart growheart arrowheart hearteyes smilinghearts kiss heartbeat heart-straight hand-heart','pulse',pink);
  define('blueheart','pulse',blue);
  define('purpleheart blackheart whiteheart','pulse',violet);
  define('broken heart-break','split',pink);
  define('fire fire-simple fire-blowtorch','flame',['#ff4545','#ff9319','#fff884']);
  define('sun star glowstar sparkles sparkle star-four crown ring','shine',gold);
  define('diamond snow snowflake','shine',blue);
  define('bolt lightning lightning-slash boom bomb','flash',gold);
  define('moon moon-stars sleep','sway',gold);
  define('eyes eye','blink',blue);
  define('hourglass hourglass-medium hourglass-high hourglass-low','turn',gold);
  define('clock alarm','tick',blue);
  define('rain cloud-rain drop cry loudcry','fall',blue);
  define('music notes mic headphones music-note music-notes microphone-stage','bounce',violet);
  define('moneywings moneybag money money-wavy currency-dollar banknote','float',['#edff9a','#80fc8c','#13bda8']);
  define('butterfly','wings',violet);
  define('rose flower flower-tulip wilted','sway',pink);
  define('wave waves wind cloud globe globe-hemisphere-west','sway',blue);
  define('dove plane rocket bird airplane-tilt rocket-launch','float',blue);
  define('user users baby person hand handshake hands-praying hand-heart smile smilinghearts smiley party confetti','nod',pink);
  define('car boat train truck motorcycle bicycle bus road steps person-simple-walk person-simple-run','drive',blue);
  define('phone bell siren chat-circle-dots envelope radio','ring',gold);
  define('tree tree-palm clover leaf cactus island','sway',['#deffac','#63ea99','#00ac87']);
  define('brain ghost butterfly planet','float',violet);
  define('sleep moon moon-stars','sway',gold);
  define('rocket plane airplane-takeoff paper-plane-tilt','fly',blue);
  define('target x-circle warning angry devil skull boxing-glove','strike',pink);
  define('waveform','meter',violet);
  define('sparkles sparkle','shine',gold);
  define('jewel diamond','shine',blue);
  define('vinyl-record compact-disc compass globe','spin',blue);
  define('arrows-clockwise arrows-counter-clockwise','turn',violet);
  define('arrow-down arrow-up arrow-right arrow-bend-left-up hand-waving','nod',blue);
  const generic = {motion:'drift',colors:violet};
  let serial=0;
  const faces={
    heart:'❤️',broken:'💔',kiss:'💋',eyes:'👁️',brain:'🧠',smile:'😊',pensive:'😔',cry:'😢',loudcry:'😭',
    fingerprint:'🆔','steering-wheel':'🚘',person:'👤',stairs:'🪜',binoculars:'🔭','arrows-counter-clockwise':'🔄',
    smiley:'😃',smilinghearts:'🥰',pinkheart:'🩷',arrowheart:'💘',pleading:'🥺',mindblown:'🤯',sleep:'😴',
    blackheart:'🖤',wilted:'🥀',wine:'🍷',cheers:'🥂',turtle:'🐢',boom:'💥',
    angry:'😡',angel:'😇',devil:'😈',ghost:'👻',skull:'💀',fire:'🔥',sparkles:'✨',glowstar:'🌟',
    moon:'🌙',sun:'☀️',rain:'🌧️',snow:'❄️',bolt:'⚡',cloud:'☁️',wave:'🌊',rose:'🌹',leaf:'🍂',
    tree:'🌳',butterfly:'🦋',dove:'🕊️',bird:'🐦',cat:'🐈',dog:'🐕',music:'🎵',notes:'🎶',mic:'🎤',
    headphones:'🎧',guitar:'🎸',crown:'👑',diamond:'💎',moneywings:'💸',moneybag:'💰',ring:'💍',
    hourglass:'⏳',alarm:'⏰',car:'🚗',plane:'✈️',rocket:'🚀',train:'🚆',boat:'⛵',nightcity:'🌃',
    globe:'🌍',house:'🏠',phone:'📱',key:'🔑',lock:'🔒',camera:'📷',coffee:'☕',trophy:'🏆',
    rainbow:'🌈',umbrella:'☔',clover:'🍀',cake:'🎂',gift:'🎁',balloon:'🎈',confetti:'🎉',dizzy:'💫',
    'chat-circle-dots':'💬','police-car':'🚓','hand-fist':'✊','hands-praying':'🙏','hand-heart':'🫶',
    'piano-keys':'🎹','hand-waving':'👋','battery-empty':'🪫','smiley-sad':'😞',steps:'👣',road:'🛣️',
    'arrow-bend-left-up':'↩️','arrow-right':'➡️','arrow-up':'⬆️','arrow-down':'⬇️','arrows-clockwise':'🔁',
    shush:'🤫',ear:'👂',hand:'✋',users:'👥',user:'👤',handshake:'🤝',baby:'👶',heartbeat:'💓',
    'map-pin':'📍',suitcase:'🧳','film-reel':'🎞️',bridge:'🌉',envelope:'✉️',door:'🚪',calendar:'📅',
    pen:'🖊️',book:'📖',wind:'💨',drop:'💧',mountains:'⛰️',bandaids:'🩹',target:'🎯',party:'🥳',
    'sun-horizon':'🌅','clock-counter-clockwise':'🕰️',lightning:'⚡','smiley-nervous':'😰',
    'smiley-melting':'🫠','paint-brush':'🎨','mask-happy':'🎭',waveform:'🔊','vinyl-record':'💿',
    siren:'🚨',shield:'🛡️',sword:'⚔️','castle-turret':'🏰',scales:'⚖️',flag:'🚩',
    'map-trifold':'🗺️',compass:'🧭',tent:'⛺','airplane-takeoff':'🛫',bicycle:'🚲',motorcycle:'🏍️',
    bus:'🚌',truck:'🚚',anchor:'⚓',planet:'🪐','shooting-star':'🌠',snowflake:'❄️',island:'🏝️',
    cactus:'🌵','tree-palm':'🌴','paw-print':'🐾',fish:'🐟',horse:'🐎',rabbit:'🐇',feather:'🪶',
    'hands-clapping':'👏','hand-peace':'✌️',eyeglasses:'👓','t-shirt':'👕',sneaker:'👟',sunglasses:'🕶️',
    bed:'🛏️',armchair:'🛋️',lamp:'💡',wall:'🧱','building-office':'🏢','graduation-cap':'🎓',
    hospital:'🏥',pill:'💊',bread:'🍞','fork-knife':'🍴','orange-slice':'🍊',cherries:'🍒',
    'ice-cream':'🍦',cookie:'🍪','soccer-ball':'⚽',basketball:'🏀',radio:'📻',television:'📺',
    'video-camera':'📹',newspaper:'📰','paper-plane-tilt':'📄',notebook:'📔','puzzle-piece':'🧩',
    infinity:'♾️',warning:'⚠️',question:'❓',bell:'🔔',link:'🔗','hourglass-low':'⌛','person-simple-run':'🏃',
    'person-simple-walk':'🚶','person-simple-swim':'🏊'
  };
  function markup(entry) {
    const key=entry?.key;
    if (typeof key!=='string' || !/^[a-z0-9-]+$/.test(key)) return '';
    // Only the bundled icon libraries supply markup. Never insert lyric text.
    const local = typeof LYRIC_SYMBOLS!=='undefined' ? LYRIC_SYMBOLS : {};
    const library = typeof PHOSPHOR!=='undefined' ? PHOSPHOR : {};
    const svg = SymbolArt(key) || NightSymbols.art(key) ||
      (Object.hasOwn(local,key) ? local[key] : Object.hasOwn(library,key) ? library[key] : '');
    if (!svg) return '';
    const {motion,colors}=groups.get(key)||generic;
    const opening=svg.slice(0,svg.indexOf('>')+1);
    let shapes=svg.slice(opening.length,svg.lastIndexOf('</svg>'));
    if (motion==='split') {
      shapes='<g class="symbol-left">'+shapes+'</g><g class="symbol-right">'+shapes+'</g>';
    }
    if (entry.strong===true) {
      const id='aura-ink-'+(++serial);
      shapes='<defs><linearGradient id="'+id+'" x1="20%" y1="0%" x2="76%" y2="100%">'+
        colors.map((color,i)=>'<stop offset="'+i*50+'%" stop-color="'+color+'"/>').join('')+
        '</linearGradient></defs><g fill="url(#'+id+')">'+shapes+'</g>';
    }
    const face=Object.hasOwn(faces,key)?faces[key]:'';
    return '<span class="word-symbol'+(entry.strong===true?' symbol-strong':'')+'" data-motion="'+motion+'" data-symbol="'+key+'" aria-hidden="true">'+opening+shapes+'</svg>'+Noto.image(face)+'</span>';
  }

  // Only the currently sung word moves. CSS preserves its phase while paused.
  let active=null;
  function animate(icon){
    if(active!==icon)active?.classList.remove('on-cue');
    active=icon;
    icon?.classList.add('on-cue');
    Noto.select(icon);
  }
  function pause(value){
    document.body.classList.toggle('cues-paused',value);
    Noto.refresh();
  }
  function enable(value){
    document.body.classList.toggle('cues-disabled',!value);
    Noto.refresh();
  }
  function motion(key){return (groups.get(key)||generic).motion}
  globalThis.AuraSymbols=Object.freeze({markup,animate,pause,enable,motion});
})();
