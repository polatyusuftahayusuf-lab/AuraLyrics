// Loaded after the lyric engine. Browser previews and the Python host do not use IPC.
if (window.__TAURI__) {
  const {invoke,Channel}=window.__TAURI__.core;
  const channel=new Channel();
  const offline=()=>showToast('Medya bağlantısı kurulamadı. AuraMedia.exe dosyasını kontrol et.');
  let desktop=false,full=false;
  window.startDesktop=async()=>{
    if(desktop)return;
    try {
      await invoke('media',{method:'desktop_active',args:[true]});
      full=await invoke('desktop',{enabled:true,top:true,full:false});
      desktop=true;
      document.body.classList.add('desktop-active');
      showToast('AuraLyrics · Ctrl+Shift+O');
    } catch {
      await send('desktop_active')(false);
      await window.restoreStudio();
      offline();
    }
  };
  window.stopDesktop=async()=>{
    if(!desktop)return;
    desktop=false;
    document.body.classList.remove('desktop-active');
    await invoke('desktop',{enabled:false,top:state.alwaysOnTop,full});
    await send('desktop_active')(false);
  };
  window.restoreStudio=async()=>{
    await window.stopDesktop();
    if(state.clickThrough)document.getElementById('chkClickThrough').click();
    if(!document.body.classList.contains('studio'))document.getElementById('expand').click();
  };
  channel.onmessage=([event,value])=>{
    if(event==='offline'){window.restoreStudio();return offline()}
    if(desktop && event==='setClickThroughState'){
      state.clickThrough=value;
      document.getElementById('chkClickThrough').checked=value;
      return window.restoreStudio();
    }
    if(['loadSettings','updateState','setClickThroughState'].includes(event)) window.auraAPI[event](value);
  };
  const send=method=>(...args)=>invoke('media',{method,args}).catch(offline);
  window.pywebview={api:{
    save_settings:send('save_settings'),set_track_offset:send('set_track_offset'),
    set_global_offset:send('set_global_offset'),media_command:send('media_command'),
    toggle_fullscreen:()=>invoke('fullscreen'),
    save_poster:(data,name)=>invoke('poster',{data,name})
  }};
  invoke('connect',{events:channel}).catch(offline);
}
