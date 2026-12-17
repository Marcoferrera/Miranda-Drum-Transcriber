"use strict";
const $ = id => document.getElementById(id);
const token = document.querySelector('meta[name="studio-token"]').content;
const app = {info:{pecas:{},wav:false,pdf:false}, cfg:null, rows:[], undo:[], bar:1, offset:0, busy:false, audioURL:"", playingFrame:0, cursor:-1};
const LIMIT=4096, LIMIT_JSON=4*1024*1024, PER_PAGE=24;
const order=["chimbal","aberto","pedal","chimbal_incerto","ride","sino","crash","caixa","bumbo"];
const warnings={
  nota_midi_nao_mapeada:"Nota fora do kit: selecione a peça",
  desvio_maior_25ms:"Fora da grade por mais de 25 ms", fora_dos_compassos:"Fora dos compassos definidos",
  tempo_invalido:"Tempo original inválido", peca_nao_suportada:"Peça não reconhecida",
  velocidade_invalida:"Intensidade inválida", colisao:"Duas batidas da mesma peça nessa posição",
  chimbal_sem_articulacao_confirmada:"Escolha fechado, aberto ou pedal", manual:"Adicionada manualmente"
};
const actions={manter:"Exportar",revisar:"Revisar",remover:"Remover"};
const el=(tag,value,cls)=>{const x=document.createElement(tag);if(value!==undefined)x.textContent=value;if(cls)x.className=cls;return x;};
const clone=rows=>rows.map(row=>({...row}));
const string=x=>String(x??"");
const time=x=>Number.isFinite(x)?x.toLocaleString("pt-BR",{minimumFractionDigits:2,maximumFractionDigits:2})+" s":"";
const normalize=s=>String(s??"").trim().toLowerCase();

function announce(message){$("error").hidden=true;$("status").textContent=message;}
function fault(message){
  $("error").textContent=message;$("error").hidden=false;
  $("error").tabIndex=-1;$("error").focus();
}
function setBusy(b){
  app.busy=b;
  for(const id of ["example","process","type","file"]) $(id).disabled=b;
  $("source-form").setAttribute("aria-busy",String(b));
  $("editor").setAttribute("aria-busy",String(b));
  syncInputs(); syncCounts();
}
async function call(path, body="", mime="application/octet-stream"){
  const response=await fetch(path,{method:"POST",headers:{"X-Studio-Token":token,"Content-Type":mime},body,cache:"no-store"});
  if(!response.ok){
    let message="A operação não pôde ser concluída.";
    try{message=(await response.json()).erro||message;}catch{}
    throw Error(message);
  }
  return response;
}
function syncInputs(){
  const kind=$("type").value;
  $("file").accept={wav:".wav,audio/wav",midi:".mid,.midi,audio/midi",csv:".csv,text/csv",session:".json,application/json"}[kind];
  $("file-help").textContent={
    wav:"WAV PCM, até 3 min e "+(app.info.max_wav_mib||96)+" MiB. Ainda não separa bateria de uma mix.",
    midi:"Canal GM 10, compasso 4/4 e tempo fixo. Lê o BPM do MIDI; se ausente, usa 120.",
    csv:"CSV UTF-8 com colunas segundo e peca (e intensidade opcional na coluna velocidade).",
    session:"Arquivo JSON salvo pelo Studio. O som não faz parte da sessão."
  }[kind];
  const hasTiming=kind==="wav"||kind==="csv";
  $("timing").hidden = !hasTiming; $("auto-wrap").hidden=kind!=="wav"; $("detector-wrap").hidden=kind!=="wav";
  for (const id of ["bpm","origin","title"]) $(id).disabled=app.busy||!hasTiming;
  $("bars").disabled=app.busy||!hasTiming||(kind==="wav"&&$("autobars").checked);
  $("process").disabled=app.busy||(kind==="wav"&&!app.info.wav)||(kind==="midi"&&!app.info.midi);
  $("with-pdf").disabled=app.busy||!app.info.pdf;
  const ready=app.info.wav&&app.info.pdf&&app.info.midi;
  $("feature-note").textContent=ready?"WAV, MIDI e PDF disponíveis.":"Exemplo e CSV funcionam sem extras. "+(!app.info.wav?"WAV indisponível. ":"")+(!app.info.pdf?"PDF indisponível. ":"")+(!app.info.midi?"Importação MIDI indisponível. ":"")+"Consulte o guia.";
}
function classification(r){
  const a=normalize(r.acao);
  if(a==="remover")return "remover";
  if(a==="manter"&&normalize(r.peca)&&normalize(r.peca)!=="chimbal_incerto")return "manter";
  return "revisar";
}
function syncCounts(){
  const keep=app.rows.filter(r=>classification(r)==="manter").length,
        remove=app.rows.filter(r=>classification(r)==="remover").length,
        pending=app.rows.length-keep-remove;
  $("count-keep").textContent=keep;
  $("count-remove").textContent=remove;
  $("count-review").textContent=pending;
  $("partial-label").hidden=!pending;
  if(!pending)$("partial").checked=false;
  $("export").disabled=!app.cfg||!keep||app.busy;
  $("session").disabled=!app.cfg||app.busy;
  $("undo").disabled=!app.undo.length||app.busy;
  $("approve-bar").disabled=!app.cfg||app.busy||eligibleInBar().length===0;
  $("add").disabled=!app.cfg||app.rows.length>=LIMIT||app.busy;
  return {keep,pending,remove};
}
function setAudio(file){
  const a=$("audio");
  a.pause();
  a.removeAttribute("src");
  if(app.audioURL)URL.revokeObjectURL(app.audioURL);
  app.audioURL=file?URL.createObjectURL(file):"";
  if(file)a.src=app.audioURL;
  a.load();
  $("transport").hidden=!file;
  app.cursor=-1;
  $("now").textContent="Sem posição de reprodução.";
}
function load(data,file=null){
  const {config,rows,fonte}=data;
  app.cfg=config;
  app.rows=clone(rows);
  app.undo=[];
  app.bar=1;
  app.offset=0;
  $("partial").checked=false;
  $("session-title").value=config.titulo;
  $("attach-audio").value="";
  $("session-meta").textContent=config.bpm+" BPM · "+config.compassos+" compasso(s) · tempo 1: "+time(config.origem);
  $("source").textContent=fonte+(file?" · "+file.name:"");
  setAudio(file);
  $("empty").hidden=true;$("editor").hidden=false;
  $("view").value="bar";
  render();
}
function guardReplace(){
  if(app.undo.length&&!window.confirm("Abrir outra entrada vai substituir as edições desta sessão. Continue só se já salvou ou não precisa delas."))return false;
  return true;
}
function pushUndo(){
  app.undo.push(clone(app.rows));
  if(app.undo.length>24)app.undo.shift();
}
function go(bar,seek=false){
  if(!app.cfg)return;
  const target=Math.max(1,Math.min(app.cfg.compassos,bar));
  if(seek&&app.audioURL&&Number.isFinite($("audio").duration)){
    const pos=app.cfg.origem+(target-1)*240/app.cfg.bpm;
    $("audio").currentTime=Math.min($("audio").duration,pos);
  }
  app.bar=target; app.offset=0; render();
}
function stepPosition(){
  if(!app.cfg||!app.audioURL)return [-1,-1];
  const t=$("audio").currentTime-app.cfg.origem;
  if(t<0)return [-1,-1];
  const step=Math.floor((t*app.cfg.bpm/15)+1e-8);
  return step>=app.cfg.compassos*16?[-1,-1]:[1+Math.floor(step/16),1+(step%16)];
}
function highlight(){
  const [bar,step]=stepPosition();
  const cells=$("track").querySelectorAll("[data-slot]");
  for(const cell of cells)cell.classList.toggle("active-step",app.bar===bar&&Number(cell.dataset.slot)===step);
}
function updateClock(){
  if(!app.audioURL||!app.cfg)return;
  const [bar,step]=stepPosition(), at=$("audio").currentTime;
  if($("follow").checked&&bar>0&&bar!==app.bar&&!$("events").contains(document.activeElement)){
    app.bar=bar;app.offset=0;render();
  }else if(app.cursor!==step)highlight();
  app.cursor=step;
  $("now").textContent=bar>0?time(at)+" · Compasso "+bar+", posição "+step:time(at)+" · Fora da grade.";
}
function renderTrack(){
  const table=el("table"), head=el("thead"), tr=el("tr"), first=el("th","Peça");
  first.scope="col";tr.append(first);
  for(let i=1;i<=16;i++){
    const ph=el("th",["","e","+","a"][(i-1)%4]||String(1+Math.floor((i-1)/4)),i%4===1?"beat":"");
    ph.scope="col";ph.dataset.slot=i;ph.setAttribute("aria-label","Posição "+i);tr.append(ph);
  }
  head.append(tr);table.append(head);
  const body=el("tbody");
  const local=app.rows.filter(r=>Number(r.compasso)===app.bar&&classification(r)!=="remover");
  const rendered=new Map();
  for(const r of local){
    const key=normalize(r.peca)+":"+r.semicolcheia;
    const old=rendered.get(key);
    rendered.set(key,old==="manter"||classification(r)==="manter"?"manter":"revisar");
  }
  const pieces=order.filter(p=>["bumbo","caixa","chimbal"].includes(p)||local.some(r=>r.peca===p));
  for(const piece of pieces){
    const row=el("tr"), name=el("th",app.info.pecas[piece]||piece);
    name.scope="row";row.append(name);
    for(let i=1;i<=16;i++){
      const mark=rendered.get(piece+":"+i);
      const td=el("td",mark==="manter"?"●":mark==="revisar"?"?":"–",i%4===1?"beat":"");
      td.dataset.slot=i;
      td.setAttribute("aria-label",mark==="manter"?"Batida para exportar":mark==="revisar"?"Batida pendente":"Sem batida");
      if(mark)td.classList.add(mark==="manter"?"on":"pending");
      row.append(td);
    }
    body.append(row);
  }
  table.append(body);$("track").replaceChildren(table);
  $("bar-number").textContent=app.bar+" / "+app.cfg.compassos;
  $("prev").disabled=app.bar===1;
  $("next").disabled=app.bar===app.cfg.compassos;
  highlight();
}
function cellSelect(label,value,options,change){
  const n=el("select");n.setAttribute("aria-label",label);
  for(const [val,name] of Object.entries(options)){
    const opt=el("option",name);opt.value=val;n.append(opt);
  }
  n.value=string(value);
  if(n.selectedIndex<0)n.selectedIndex=0;
  n.addEventListener("change",()=>change(n.value,n));
  return n;
}
function cellNumber(label,value,min,max,change){
  const n=el("input");n.type="number";n.min=min;n.max=max;n.step=1;n.value=string(value);n.setAttribute("aria-label",label);
  n.addEventListener("change",()=>{
    if(!n.value||!n.checkValidity()){n.reportValidity();n.value=string(value);return;}
    value=n.value;change(n.value,n);
  });return n;
}
function eligibleInBar(){
  if(!app.cfg) return [];
  const taken=new Map();
  const key=r=>normalize(r.peca)+":"+Number(r.semicolcheia);
  for(const r of app.rows)
    if(+r.compasso===app.bar&&classification(r)!=="remover")
      taken.set(key(r),(taken.get(key(r))||0)+1);
  return app.rows.filter(r=>+r.compasso===app.bar&&classification(r)==="revisar"
    && r.peca&&r.peca!=="chimbal_incerto"&&app.info.pecas[r.peca]&&taken.get(key(r))===1
    && Number.isInteger(+r.semicolcheia)&&+r.semicolcheia>=1&&+r.semicolcheia<=16
    && Number.isInteger(+r.velocidade)&&+r.velocidade>=1&&+r.velocidade<=127
    && !r.aviso);
}
$("approve-bar").addEventListener("click",()=>{
  const rows=eligibleInBar(); if(!rows.length)return;
  if(!window.confirm("Depois de ouvir o compasso "+app.bar+", confirmar "+rows.length+
     " batida(s) sem alerta? Chimbal incerto, colisões e outros avisos continuam em revisão."))return;
  pushUndo();for(const r of rows)r.acao="manter";
  $("partial").checked=false;render();announce(rows.length+" batida(s) confirmada(s) neste compasso.");
});
function setRow(idx,k,v,input){
  if(app.busy){ input.value=app.rows[idx][k];return; }
  if(k==="acao"&&v==="manter"){
    const r=app.rows[idx], p=normalize(r.peca);
    if(!p||p==="chimbal_incerto"||!app.info.pecas[p]||!(+r.compasso>=1&&+r.compasso<=app.cfg.compassos&&+r.semicolcheia>=1&&+r.semicolcheia<=16&&+r.velocidade>=1&&+r.velocidade<=127)){
      input.value=classification(r);
      fault("Para exportar uma batida, informe a peça (no chimbal, escolha a articulação), compasso, posição e intensidade.");
      return;
    }
    if(app.rows.some((x,j)=>idx!==j&&classification(x)==="manter"&&+x.compasso===+r.compasso&&+x.semicolcheia===+r.semicolcheia&&normalize(x.peca)===p)){
      input.value=classification(r); fault("Já existe uma batida dessa peça na posição. Mude a posição ou marque uma delas para revisão.");return;
    }
  }
  pushUndo();app.rows[idx][k]=v;
  if(k!=="acao"&&app.rows[idx].acao==="manter"){
    app.rows[idx].acao="revisar";
    input.closest("tr").querySelector("select.decision").value="revisar";
    announce("Batida alterada. Marque Exportar depois de conferir a edição.");
  }
  syncCounts(); $("partial").checked=false; renderTrack();
}
function renderRows(){
  const mode=$("view").value;
  const ids=app.rows.map((r,i)=>[r,i]).filter(([r])=>mode==="all"||(mode==="pending"&&classification(r)==="revisar")||(mode==="bar"&&Number(r.compasso)===app.bar));
  const pages=Math.max(1,Math.ceil(ids.length/PER_PAGE));
  app.offset=Math.max(0,Math.min(pages-1,app.offset));
  const frag=document.createDocumentFragment();
  for(const [r,index] of ids.slice(app.offset*PER_PAGE,(app.offset+1)*PER_PAGE)){
    const id=index+1, row=el("tr"), cell=el("td"), timing=r.segundo_original!==""?time(Number(r.segundo_original)):null;
    cell.append(el("span",timing||"Manual"));
    const display=string(r.aviso).split("|").filter(Boolean).map(x=>warnings[x]||x).join(" · ");
    if(display)cell.append(el("span",display,"source-note"));
    row.append(cell);
    const add=control=>{const td=el("td");td.append(control);row.append(td);};
    const upd=k=>(v,input)=>setRow(index,k,v,input);
    add(cellSelect("Peça da batida "+id,r.peca,{"":"Escolher",...app.info.pecas},upd("peca")));
    add(cellNumber("Compasso da batida "+id,r.compasso,1,app.cfg.compassos,upd("compasso")));
    add(cellNumber("Posição da batida "+id,r.semicolcheia,1,16,upd("semicolcheia")));
    add(cellNumber("Intensidade da batida "+id,r.velocidade,1,127,upd("velocidade")));
    const decision=cellSelect("Decisão da batida "+id,classification(r),actions,upd("acao"));
    decision.className="decision";add(decision);frag.append(row);
  }
  if(!ids.length){const r=el("tr"),c=el("td","Nenhuma batida neste filtro.");c.colSpan=6;r.append(c);frag.append(r);}
  $("events").replaceChildren(frag);
  $("rows-summary").textContent=ids.length+" evento(s) · página "+(app.offset+1)+" / "+pages;
  $("rows-prev").disabled=app.offset===0;
  $("rows-next").disabled=app.offset===pages-1;
}
function render(){
  if(!app.cfg)return;
  renderTrack();renderRows();syncCounts();
}
function download(data,name){
  const url=URL.createObjectURL(data),link=el("a");
  link.href=url;link.download=name;document.body.append(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),60000);
}
function checkedTitle(){
  const title=$("session-title").value.trim();
  if(!title||title.length>100)throw Error("Informe um título de sessão com 1 a 100 caracteres.");
  app.cfg.titulo=title;return title;
}
$("type").addEventListener("change",()=>{$("file").value="";syncInputs();});
$("autobars").addEventListener("change",syncInputs);
$("example").addEventListener("click",async()=>{
  if(!guardReplace())return;
  setBusy(true); announce("Carregando o gabarito…");
  try{load(await (await call("/api/example")).json());announce("Exemplo carregado: 33 batidas conhecidas em quatro compassos.");$("session-title").focus();}
  catch(e){fault(e.message);}finally{setBusy(false);}
});
$("source-form").addEventListener("submit",async e=>{
  e.preventDefault();
  const f=$("file").files[0], kind=$("type").value;
  if(!f||!guardReplace())return;
  const max=kind==="wav"?(app.info.max_wav_mib||96)*1024*1024:kind==="csv"?1024*1024:kind==="midi"?2*1024*1024:LIMIT_JSON;
  if(f.size>max){fault("Arquivo acima do limite para esta prévia.");return;}
  let params=new URLSearchParams({bpm:$("bpm").value,origem:$("origin").value,
    compassos:kind==="wav"&&$("autobars").checked?"auto":$("bars").value,titulo:$("title").value,modo:$("detector").value});
  setBusy(true);announce(kind==="wav"?"Analisando o WAV localmente. Aguarde…":"Abrindo a entrada…");
  try{
    const applied=await(await call("/api/"+kind+(kind==="wav"||kind==="csv"?"?"+params:""),f)).json();
    load(applied,kind==="wav"?f:null);
    announce(applied.rows.length+" batida(s) na sessão. "+(kind==="wav"?"As sugestões precisam de revisão.":"Confira o resumo antes de exportar.")+(applied.ignoradas?" Notas fora do canal 10 ignoradas: "+applied.ignoradas+".":""));
    $("session-title").focus();
  }catch(e){fault(e.message);}finally{setBusy(false);}
});
$("prev").addEventListener("click",()=>go(app.bar-1,true));
$("next").addEventListener("click",()=>go(app.bar+1,true));
$("view").addEventListener("change",()=>{app.offset=0;renderRows();});
$("rows-prev").addEventListener("click",()=>{app.offset--;renderRows();});
$("rows-next").addEventListener("click",()=>{app.offset++;renderRows();});
$("undo").addEventListener("click",()=>{
  const old=app.undo.pop(); if(!old)return;
  app.rows=old; $("partial").checked=false;render();announce("Última edição desfeita.");
});
$("add").addEventListener("click",()=>{
  if(!app.cfg||app.rows.length>=LIMIT)return;
  pushUndo();app.rows.push({linha_fonte:"manual",segundo_original:"",peca_original:"",compasso:app.bar,
    semicolcheia:1,peca:"",velocidade:90,acao:"revisar",aviso:"manual",desvio_ms:""});
  $("view").value="bar";
  app.offset=Math.ceil(app.rows.filter(r=>+r.compasso===app.bar).length/PER_PAGE)-1;
  $("partial").checked=false;render();announce("Batida adicionada para revisão. Defina peça e posição.");
  $("events").querySelector('select[aria-label="Peça da batida '+app.rows.length+'"]')?.focus();
});
$("session").addEventListener("click",()=>{
  try{
    checkedTitle();
    const body=JSON.stringify({formato:"miranda-studio-1",config:app.cfg,rows:app.rows},null,2);
    download(new Blob([body],{type:"application/json"}),"miranda-sessao.json");
    announce("Sessão salva. O WAV original não está incluído.");
  }catch(e){fault(e.message);}
});
$("export").addEventListener("click",async()=>{
  if(!app.cfg||app.busy)return;
  const totals=syncCounts();
  if(totals.pending&&!$("partial").checked){
    fault("Há batidas pendentes. Revise-as ou marque a autorização para exportar apenas as confirmadas.");
    return;
  }
  try{
    checkedTitle();
    setBusy(true);announce("Gerando os arquivos de saída…");
    const r=await call("/api/export",JSON.stringify({...app.cfg,rows:app.rows,pdf:$("with-pdf").checked,
      confirmar_parcial:$("partial").checked}),"application/json");
    const count=r.headers.get("X-Eventos-Exportados");
    download(await r.blob(),"miranda-exportacao.zip");
    announce("ZIP pronto com "+count+" batida(s). A revisão completa foi incluída no CSV.");
  }catch(e){fault(e.message);}finally{setBusy(false);}
});
$("attach-audio").addEventListener("change",()=>{
  const file=$("attach-audio").files[0];
  if(file){
    setAudio(file);
    announce("Áudio ligado à sessão sem reanalisar. Use o mesmo WAV e o tempo 1 da sessão.");
  }
});
const audio=$("audio");
audio.addEventListener("play",()=>{
  cancelAnimationFrame(app.playingFrame);
  let last=0;
  const tick=ms=>{
    if(audio.paused||audio.ended)return;
    if(ms-last>=70){updateClock();last=ms;}
    app.playingFrame=requestAnimationFrame(tick);
  };
  app.playingFrame=requestAnimationFrame(tick);
});
for(const event of ["timeupdate","seeked","pause","ended"])audio.addEventListener(event,updateClock);
document.addEventListener("keydown",e=>{
  if(e.code!=="Space"||e.repeat||e.defaultPrevented||e.altKey||e.ctrlKey||e.metaKey||!app.audioURL)return;
  if(e.target.closest("input, textarea, select, button, a, audio, [contenteditable]"))return;
  e.preventDefault();
  if(audio.paused)audio.play().catch(()=>fault("Não consegui reproduzir o WAV neste navegador."));
  else audio.pause();
});
(async()=>{
  try{
    const response=await fetch("/api/info",{cache:"no-store"});
    if(!response.ok)throw Error();
    app.info=await response.json();syncInputs();if(app.cfg)render();
  }catch{fault("O motor local não respondeu. Abra novamente o endereço mostrado pelo Studio.");}
})();
