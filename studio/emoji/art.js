// Each moving part has its own pivot. Keep an identical viewBox across word cues.
const SymbolArt=(()=>{
  const eye='<g class="lid"><path fill-rule="evenodd" d="M.5 16Q16-6 31.5 16Q16 38 .5 16ZM8 16a8 8 0 1 0 16 0 8 8 0 1 0-16 0"/><g class="pupil"><circle cx="16" cy="16" r="6.9"/><circle class="ink" cx="16" cy="16" r="4.4"/><circle cx="14.3" cy="14" r="1.65" fill="white"/><circle cx="18.6" cy="17.9" r=".85" fill="#fff"/></g></g>';
  const drop='<path d="M16 1C13 7 5 13 5 20a11 11 0 0 0 22 0C27 14 19 6 16 1"/><path d="M9 19q0 5 4 6" stroke="white" opacity=".74" stroke-width="2.3" stroke-linecap="round" fill="none"/>';
  const star='<path d="M16 0C18 11 21 14 32 16C21 18 18 21 16 32C14 21 11 18 0 16C11 14 14 11 16 0"/>';
  const cloud='<path d="M7 21a6 6 0 0 1-1-12 9 9 0 0 1 17.6-1A6.5 6.5 0 1 1 25 21Z"/>';
  const moon='<path d="M29.8 19.3A14.5 14.5 0 1 1 12.7 2A12.5 12.5 0 0 0 29.8 19.3"/>';
  const line='fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"';
  const bars=[10,18,27,15,9].map((h,i)=>'<rect class="meter" style="animation-delay:-'+(i*147)+'ms" x="'+(1+i*6)+'" y="'+(16-h/2)+'" width="4.4" height="'+h+'" rx="2.2"/>').join('');
  const rain=[9,16,23].map((x,i)=>'<path class="shower" style="animation-delay:-'+i*172+'ms" d="M'+x+' 22l-2 6" '+line+' stroke-width="3"/>').join('');
  const shapes={
    eyes:eye,eye,
    cry:'<g transform="translate(0 -3)">'+eye+'</g><g class="tear"><g transform="translate(19 18) scale(.46)">'+drop+'</g></g>',
    drop,moon:moon+'<g class="glint"><g transform="translate(16 1) scale(.44)">'+star+'</g></g>',
    sparkles:'<g transform="translate(0 6) scale(.79)">'+star+'</g><g class="glint"><g transform="translate(19 0) scale(.4)">'+star+'</g></g><circle cx="26" cy="25" r="2"/>',
    fire:'<path class="flame-tip" d="M14 0C28 7 32 21 24 28C15 36 1 28 3 16Q4 11 8 8Q7 15 11 14Q17 9 14 0"/><path class="core" d="M18 13C22 21 13 19 12 23Q10 29 16 30C24 29 25 20 18 13"/>',
    sun:'<circle cx="16" cy="16" r="9"/><g class="rays">'+Array.from({length:8},(_,i)=>'<rect transform="rotate('+i*45+' 16 16)" x="14.5" y=".3" rx="1.5" width="3" height="5"/>').join('')+'</g>',
    rain:cloud+rain,cloud:'<g transform="translate(0 5)">'+cloud+'</g>',
    waveform:bars,music:'<path d="M9 6L29 2V22a6 5 0 1 1-4-5V9L13 12V25a6 5 0 1 1-4-5Z"/><g class="glint"><g transform="translate(-1 9) scale(.3)">'+star+'</g></g>',
    bolt:'<path d="M18 1H26L19 13H29L9 32L13 19H3L12 1Z"/><path class="core" d="M18 2L9 16H16L11 28L21 14H15L22 2Z"/>',
    clock:'<path fill-rule="evenodd" d="M1 16a15 15 0 1 0 30 0 15 15 0 1 0-30 0M5 16a11 11 0 1 0 22 0 11 11 0 1 0-22 0"/><rect class="hand" x="14.5" y="6" width="3" height="12" rx="1.5"/><path d="M16 16l6 3" '+line+' stroke-width="3"/>',
    heart:'<path d="M16 30C-11 14 5-6 16 6C27-6 43 14 16 30Z"/><path d="M6 11Q7 6 11 7" '+line+' stroke-width="2.5" class="shine-mark"/>',
    wave:'<path d="M0 24Q6 24 10 13C14 1 28 2 30 13Q24 9 21 14Q18 21 31 22Q22 33 0 24"/><path class="core" d="M4 24Q11 24 15 16Q15 25 26 24Q18 29 4 24"/>',
    diamond:'<path d="M1 12L8 3H24L31 12L16 30Z"/><path class="core" d="M1 12L8 3L12 12L16 30L21 12H31L24 3L21 12L16 3L12 12Z"/><g class="glint"><g transform="translate(16 -2) scale(.36)" fill="white">'+star+'</g></g>'
  };
  shapes.loudcry=shapes.cry;
  shapes.notes=shapes.music;
  shapes.lightning=shapes.bolt;
  shapes.alarm=shapes.clock;
  shapes.waves=shapes.wave;
  return key=>Object.hasOwn(shapes,key)?'<svg viewBox="0 0 32 32" fill="currentColor">'+shapes[key]+'</svg>':'';
})();
