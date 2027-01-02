// Read only the bundled files listed in the generated manifest.
const Noto=(()=>{
  const reduced=globalThis.matchMedia?.('(prefers-reduced-motion: reduce)');
  let active=null;
  function image(face){
    if(!face)return '';
    const code=face.codePointAt(0).toString(16);
    if(!Object.hasOwn(NOTO_FILES,code))return '';
    const base='studio/emoji/noto/'+code;
    return '<img class="noto" alt="" draggable="false" src="'+base+'.svg"'+
      (NOTO_FILES[code]?' data-animated="'+base+'.webp"':'')+'>';
  }
  function palette(primary,secondary,highlight){
    // Map source luminance to ink, tinted midtones and pearly highlights.
    // Keep the pupil dark even on a nearly white album cover.
    const table=document.getElementById('notoPalette');
    Array.from(table.children).forEach((channel,i)=>{
      const tint=(primary[i]*.43+secondary[i]*.57)/255;
      const light=highlight[i]/255;
      const stops=[.02+.09*tint,.085+.54*tint,.34+.61*tint,.65+.25*tint+.10*light,.93+.07*light];
      channel.setAttribute('tableValues',stops.map(x=>x.toFixed(3)).join(' '));
    });
  }
  function still(el){
    if(!el)return;
    el.classList.remove('noto-playing');
    const img=el.querySelector('.noto[data-animated]');
    if(img && img.getAttribute('src')===img.dataset.animated)
      img.src=img.dataset.animated.replace('.webp','.svg');
  }
  function refresh(){
    if(!active)return;
    const body=document.body;
    if(reduced?.matches||body.matches('.cues-disabled,.cues-paused,[data-symbol-mode=mono]')||
       (body.dataset.performance==='night'&&body.dataset.symbolMode!=='emoji'))return still(active);
    const img=active.querySelector('.noto[data-animated]');
    if(!img)return;
    img.src=img.dataset.animated;
    active.classList.add('noto-playing');
  }
  function select(el){
    if(active!==el)still(active);
    active=el;
    refresh();
  }
  reduced?.addEventListener?.('change',refresh);
  return {palette,image,select,refresh};
})();
