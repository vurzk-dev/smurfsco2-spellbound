// Start page: choose a village, change settings, start the game; and the small menu inside the game.
const TEXT={
  tr:{resume:'Devam et',villages:'Köylerim',create:'Yeni köy',settings:'Ayarlar',back:'Geri',play:'Oyna',rename:'Adını değiştir',remove:'Sil',
    copies:'Yedekler',copiesOf:'{name}: yedekler',empty:'Boş yuva',restore:'Buna dön',sureRestore:'Köy bu hâline dönsün mü?',yesRestore:'Evet, dön',copyNote:'Köyü her açtığında eski hâli buraya kopyalanır. Geri dönersen şimdiki hâli de yedeklenir.',
    sure:'Bu köy silinsin mi?',yes:'Evet, sil',no:'Vazgeç',name:'Köyünün adı',start:'Köyü kur',save:'Kaydet',first:'İlk köyüm',level:'Seviye',houses:'ev',mushrooms:'mantar',
    broken:'Bu kayıt okunamıyor',language:'Dil',volume:'Ses',quality:'Görüntü kalitesi',high:'Yüksek',medium:'Orta',low:'Düşük (daha hızlı)',full:'Tam ekran',window:'Pencereye dön',
    grow:'{what}: {n}. aşama',refill:'{what}: yeni dilekler',growing:'Bir sonraki aşama için gerekenler:',refilling:'Dilek haklarını tazelemek için:',pay:'Büyüt',payRefill:'Tazele',lack:'Eksikler var. Biraz daha biriktir!',menu:'Menü',go:'Oyuna dön',leave:'Ana menüye dön',leaving:'Kaydediliyor…',fail:'Sunucuya ulaşılamadı. Sunucunun açık olduğundan emin ol.',player:'Flash oynatıcısı (Ruffle) indirilemedi. İnternet bağlantını kontrol et.'},
  es:{resume:'Continuar',villages:'Mis aldeas',create:'Nueva aldea',settings:'Ajustes',back:'Volver',play:'Jugar',rename:'Cambiar nombre',remove:'Borrar',
    copies:'Copias',copiesOf:'{name}: copias',empty:'Espacio libre',restore:'Recuperar',sureRestore:'¿Volver a esta copia?',yesRestore:'Sí, volver',copyNote:'Cada vez que abres la aldea se guarda aquí una copia. Si vuelves atrás, también se guarda la aldea de ahora.',
    sure:'¿Borrar esta aldea?',yes:'Sí, borrar',no:'Cancelar',name:'Nombre de tu aldea',start:'Fundar aldea',save:'Guardar',first:'Mi primera aldea',level:'Nivel',houses:'casas',mushrooms:'setas',
    broken:'No se puede leer esta partida',language:'Idioma',volume:'Sonido',quality:'Calidad de imagen',high:'Alta',medium:'Media',low:'Baja (más rápida)',full:'Pantalla completa',window:'Salir de pantalla completa',
    grow:'{what}: fase {n}',refill:'{what}: nuevos deseos',growing:'Para la siguiente fase hace falta:',refilling:'Para recuperar los deseos:',pay:'Mejorar',payRefill:'Recuperar',lack:'Aún faltan cosas. ¡Reúne un poco más!',menu:'Menú',go:'Volver al juego',leave:'Ir al menú principal',leaving:'Guardando…',fail:'No se pudo contactar con el servidor. Comprueba que esté abierto.',player:'No se pudo descargar el reproductor Flash (Ruffle). Comprueba tu conexión a internet.'}};
const LANGS={tr:['tr_TR','Türkçe'],es:['es_ES','Español']};
const read=(k,or)=>{try{return localStorage.getItem(k)??or;}catch(e){return or;}};
const keep=(k,v)=>{try{localStorage.setItem(k,v);}catch(e){}};
let lang=read('dil','tr');if(!LANGS[lang])lang='tr';
let volume=Math.min(100,Math.max(0,+read('ses',50)||0)),quality=read('kalite','high');if(!['high','medium','low'].includes(quality))quality='high';
let saves=[],village='';
const $=id=>document.getElementById(id),t=k=>TEXT[lang][k];
function el(tag,props={},...kids){const e=Object.assign(document.createElement(tag),props);e.append(...kids);return e;}
const button=(text,onclick,cls='')=>el('button',{type:'button',className:'btn '+cls,textContent:text,onclick});
async function api(action,data){
  const r=await fetch('/api/'+action,data&&{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const d=await r.json();if(!r.ok)throw Error(d.error);return d;
}
const title=s=>s.name||t('first');
const board=(head,...kids)=>$('board').replaceChildren(...(head?[el('h2',{textContent:head})]:[]),...kids);
const problem=k=>{$('board').querySelector('.error')?.remove();$('board').append(el('p',{className:'paper error',role:'alert',textContent:t(k)}));};
const attempt=f=>async(...a)=>{try{await f(...a);}catch(e){console.warn('menu',e);problem('fail');}};

const home=attempt(async()=>{
  document.documentElement.lang=lang;
  board('');saves=await api('saves');
  const last=saves.find(s=>!s.broken),b=button('',()=>play(last.id),'main');
  if(last)b.append(t('resume'),el('span',{textContent:`${title(last)} · ${t('level')} ${last.level}`}));
  board('',...(last?[b]:[]),...(saves.length?[button(t('villages'),villages)]:[]),button(t('create'),()=>naming(),last?'':'main'),button(t('settings'),settings));
  $('board').querySelector('button').focus({preventScroll:true});
});
const facts=s=>{
  const when=new Date(s.played*1000).toLocaleString(lang,{dateStyle:'medium',timeStyle:'short'}),n=new Intl.NumberFormat(lang);
  return s.broken?t('broken'):`${t('level')} ${s.level} · ${s.houses} ${t('houses')} · ${n.format(s.blue)} ${t('mushrooms')} · ${when}`;
};
const SLOTS=5;
const copies=attempt(async s=>{
  const found=await api('copies',{id:s.id}),list=el('ul',{id:'saves'});
  for(let i=0;i<SLOTS;i++){
    const c=found[i];
    if(!c){list.append(el('li',{className:'empty',textContent:`${i+1}. ${t('empty')}`}));continue;}
    const row=el('div',{className:'row'});
    const normal=()=>row.replaceChildren(el('small',{className:'grow',textContent:facts(c)}),...(c.broken?[]:[button(t('restore'),ask,'small')]));
    const ask=()=>{const no=button(t('no'),normal,'small');
      row.replaceChildren(el('span',{className:'grow',textContent:t('sureRestore')}),button(t('yesRestore'),attempt(async()=>{await api('restore',{id:s.id,stamp:c.stamp});await villages();}),'small main'),no);no.focus();};
    normal();list.append(el('li',{},el('b',{textContent:`${i+1}. ${title(c)}`}),row));
  }
  board(t('copiesOf').replace('{name}',()=>title(s)),el('p',{className:'paper note',textContent:t('copyNote')}),list,button(t('back'),villages));
});
const villages=attempt(async()=>{
  saves=await api('saves');
  if(!saves.length)return home();
  const list=el('ul',{id:'saves'});
  for(const s of saves){
    const row=el('div',{className:'row'}),li=el('li',{},el('b',{textContent:title(s)}),
      el('small',{textContent:facts(s)}),row);
    const normal=()=>row.replaceChildren(...(s.broken?[]:[button(t('play'),()=>play(s.id),'small main grow'),button(t('rename'),()=>naming(s),'small')]),...(s.copies?[button(t('copies'),()=>copies(s),'small')]:[]),button(t('remove'),ask,'small'));
    const ask=()=>{const no=button(t('no'),normal,'small');
      row.replaceChildren(el('span',{className:'grow',textContent:t('sure')}),button(t('yes'),attempt(async()=>{await api('delete',{id:s.id});await villages();}),'small red'),no);no.focus();};
    normal();list.append(li);
  }
  board(t('villages'),list,button(t('back'),home));
});
function naming(s){
  const input=el('input',{type:'text',maxLength:16,required:true,value:s?title(s):'',autocomplete:'off'});input.setAttribute('aria-label',t('name'));
  const form=el('form',{className:'board-form',onsubmit:attempt(async e=>{
    e.preventDefault();const name=input.value.trim();if(!name)return input.focus();
    const go=form.querySelector('.main');go.disabled=true;
    try{if(s){await api('rename',{id:s.id,name});await villages();}else await play((await api('new',{name})).id);}finally{go.disabled=false;}
  })},input,el('div',{className:'row',style:'margin-top:10px'},el('button',{className:'btn main grow',textContent:t(s?'save':'start')}),button(t('back'),s?villages:home)));
  board(t('name'),form);input.focus();input.select();
}
const choice=(head,value,options,change)=>el('label',{className:'paper'},head,el('select',{onchange:e=>change(e.target.value)},...options.map(([v,text])=>el('option',{value:v,textContent:text,selected:v===value}))));
const sound=()=>el('label',{className:'paper'},t('volume'),el('input',{type:'range',min:0,max:100,step:5,value:volume,oninput:e=>{volume=+e.target.value;keep('ses',volume);loud();}}));
const screen_=()=>button(t(document.fullscreenElement?'window':'full'),e=>{
  const b=e.currentTarget;(document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen()).then(()=>b.textContent=t(document.fullscreenElement?'window':'full'),()=>{});});
function settings(){
  board(t('settings'),
    choice(t('language'),lang,Object.entries(LANGS).map(([k,v])=>[k,v[1]]),v=>{lang=v;keep('dil',v);document.documentElement.lang=v;settings();}),
    sound(),choice(t('quality'),quality,['high','medium','low'].map(k=>[k,t(k)]),v=>{quality=v;keep('kalite',v);}),screen_(),button(t('back'),home));
}

// ---- the game itself ----
const loud=()=>{if(window.player)window.player.volume=volume/100;};
const play=attempt(async id=>{
  if(!window.RufflePlayer?.newest)return problem('player');
  await api('play',{id,sound:volume>0});village=id;
  const h='//'+location.host,p=window.RufflePlayer.newest().createPlayer();
  $('menu').hidden=true;$('bar').hidden=false;$('bar').textContent='☰ '+t('menu');
  $('game').append(p);window.player=p;
  p.load({url:'/cdn/Smurfs2.swf',base:'/cdn/',allowScriptAccess:true,autoplay:'on',unmuteOverlay:'hidden',letterbox:'off',
    scale:'noscale',salign:'tl',logLevel:'warn',playerVersion:32,maxExecutionDuration:60,quality,
    parameters:{baseUri:`${h}/k/${id}/`,cdn:h+'/cdn',static:h+'/static',locale:LANGS[lang][0],meta:'1',token:'player',isNewPlayer:'0',currencyUsed:'USD'}}).then(loud);        // loading resets the volume
});
// The wheel brings the village nearer or further. The client has a door for it (and turns the pages of an open window with it), but nobody called.
let turned=0,rested=0;
addEventListener('wheel',e=>{
  if(!window.player||document.querySelector('dialog[open]'))return;
  e.preventDefault();                                        // lists inside the game still get it
  if(e.timeStamp-rested>250)turned=0;                        // a new turn of the wheel; a touchpad sends many small ones
  rested=e.timeStamp;turned+=e.deltaY*[1,33,400][e.deltaMode];
  if(Math.abs(turned)<40)return;
  try{window.player.handleMouseWheel(turned<0?3:-3);}catch(err){}      // up is nearer; still loading
  turned=0;
},{capture:true,passive:false});
// The game collects what the player does and reports it every few seconds; this makes it report now.
const push=()=>{try{window.player.pushUpdate();return true;}catch(e){return false;}};
const wait=ms=>new Promise(r=>setTimeout(r,ms));
// The yellow button beside a wonder used to open the shop of Facebook. The next stage costs things from the chest instead.
window.buy=async(kind,item,done)=>{
  const answer=ok=>window.player[done](ok),d=$('stage'),wonder=item.replace(/_\d+$/,'');
  if(kind!=='wonder_upgrade')return answer(false);
  let paid=false;
  try{
    push();await wait(700);
    const s=await api('wonder',{id:village,wonder,lang}),n=new Intl.NumberFormat(lang);
    const go=button(t(s.refill?'payRefill':'pay'),async()=>{
      go.disabled=true;
      try{await api('wonder',{id:village,wonder,lang,pay:true});paid=true;d.close();}catch(e){console.warn('wonder',e);go.before(el('p',{className:'paper error',role:'alert',textContent:t('fail')}));}
    },'main');
    go.disabled=!s.ready;
    d.replaceChildren(el('div',{className:'board'},el('h2',{textContent:t(s.refill?'refill':'grow').replace('{what}',s.title).replace('{n}',s.level+1)}),
      el('div',{className:'paper'},el('p',{textContent:t(s.refill?'refilling':'growing')}),
        el('ul',{id:'needs'},...s.rows.map(r=>el('li',{className:r.have<r.need?'lack':''},el('img',{src:r.icon,alt:''}),el('span',{className:'grow',textContent:r.name}),el('b',{textContent:`${n.format(r.have)} / ${n.format(r.need)}`}))))),
      ...(s.ready?[]:[el('p',{className:'paper',textContent:t('lack')})]),go,button(t('no'),()=>d.close())));
    d.onclose=()=>{answer(paid);if(paid)push();};
    d.showModal();
  }catch(e){console.warn('wonder',e);answer(false);}
};
$('bar').onclick=()=>{
  const d=$('pause'),leave=button(t('leave'),async()=>{
    leave.disabled=true;leave.textContent=t('leaving');
    for(let i=0;i<3;i++){push();await wait(700);}
    location.reload();
  });
  d.replaceChildren(el('div',{className:'board'},el('h2',{textContent:t('menu')}),button(t('go'),()=>d.close(),'main'),sound(),screen_(),leave));
  d.showModal();
};
home();
