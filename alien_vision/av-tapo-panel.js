/* Common native control panel. Credentials are sent once; server retains
 * authorization in memory or an explicitly enabled encrypted local vault. */
(() => {
 "use strict";
 const root=new URL("../",document.currentScript.src);
 const node=(parent,tag,text="")=>{const el=document.createElement(tag);el.textContent=text;parent.append(el);return el;};
 window.avTapoPanel=function(parent,camera,kind="all",valid=()=>parent.isConnected,onBusy=()=>{},profile=null){
  const allowed=k=>!profile||profile.visible?.[k]!==false;
  const panel=node(parent,"section");panel.className="av-direct";
  panel.style.cssText="max-width:100%;margin:0;padding:10px;border:0";
  node(panel,"h3","ALIEN TAPO NATIVE — "+camera);
  const status=node(panel,"p","A consultar sessão local…");status.setAttribute("role","status");
  const login=node(panel,"div");login.hidden=true;
  node(login,"p","Autentica uma vez. Podes guardar as credenciais cifradas no NVR para reutilizar depois de reiniciar. Só este administrador pode utilizar a autorização guardada.");
  const ul=node(login,"label","Utilizador "),user=node(ul,"input");user.value="admin";user.autocomplete="off";user.maxLength=128;
  const pl=node(login,"label","Palavra-passe "),password=node(pl,"input");password.type="password";password.autocomplete="new-password";password.maxLength=256;
  for(const i of [user,password])i.style.cssText="background:#202020!important;color:#fff!important;-webkit-text-fill-color:#fff!important;caret-color:white;border:1px solid #777;border-radius:4px;padding:8px;max-width:100%;color-scheme:dark";
  const rememberLabel=node(login,"label",""),remember=node(rememberLabel,"input");remember.type="checkbox";remember.checked=true;rememberLabel.append(document.createTextNode(" Guardar credenciais neste NVR"));
  const probe=node(login,"button","Autenticar e consultar capacidades");probe.type="button";
  const controls=node(panel,"div"),tools=node(panel,"div");tools.hidden=true;
  const refresh=node(tools,"button","Atualizar capacidades"),forget=node(tools,"button","Desligar autorização");
  refresh.type=forget.type="button";
  let busy=false,info=null;
  const messages={busy:"Outro pedido em execução.",cooldown:"Aguarda antes de repetir.",failed:"Não foi possível comunicar com a câmara. Não repetir automaticamente.",command_failed:"O comando não foi confirmado pela câmara. A autorização mantém-se; não repetir automaticamente.",unsupported:"Esta capacidade não foi confirmada pela câmara.",blocked:"Comando recusado: verifica ronda, seguimento, privacidade ou presets.",accepted:"Comando aceite pela câmara. Confirma o efeito físico no vídeo."};
  function enable(flag){busy=flag;onBusy(flag);for(const b of panel.querySelectorAll("button,input,select"))b.disabled=flag;}
  function connected(d){info=d;login.hidden=true;tools.hidden=false;password.value="";status.textContent=(d.cached?"Autorização guardada · ":"Autenticado localmente · ")+(d.model||"modelo não identificado")+(d.firmware&&kind==="all"?" · "+d.firmware:"")+(d.saved?" · Credenciais guardadas":d.save_failed?" · Não foi possível guardar credenciais":"");render();}
  function disconnected(msg){info=null;login.hidden=false;tools.hidden=true;controls.replaceChildren();status.textContent=msg;}
  async function send(action,value,credentials=false){
   if(busy||!valid())return;
   if(credentials&&(!user.value||!password.value))return;
   if(!["probe","status","disconnect"].includes(action)&&!info)return;
   if(!["probe","status","disconnect","move"].includes(action)&&!confirm("Executar "+action+" em "+camera+"?"))return;
   enable(true);if(action!=="status")status.textContent="A comunicar diretamente com a câmara…";
   try{
    const body={camera,action,confirmed:true};
    if(!["status","disconnect"].includes(action))body.value=value;
    if(credentials){body.user=user.value;body.password=password.value;body.remember=remember.checked;}
    const r=await fetch(new URL("api/alien-vision/tapo-native",root),{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Content-Type":"application/json","X-CSRF-Token":"1"},body:JSON.stringify(body),signal:AbortSignal.timeout(60000)});
    const d=await r.json();if(!valid())return;
    if(!r.ok){status.textContent=d.message||"Pedido recusado.";if(action==="status")login.hidden=false;return;}
    if(d.status==="authenticated")connected(d);
    else if(d.status==="login_required"||d.status==="disconnected")disconnected(d.status==="disconnected"?"Autorização desligada.":"Autentica a câmara uma vez para utilizar todos os controlos.");
    else if(d.status==="accepted"){if(d.info)info=d.info;render();status.textContent=messages.accepted;if("state" in d&&d.state===null)status.textContent+=" Estado não confirmado; atualiza capacidades.";}
    else{status.textContent=messages[d.status]||"Resposta não confirmada.";if(d.status==="failed"){password.value="";if(!info)login.hidden=false;}else if(action==="status")login.hidden=false;}
   }catch{if(valid()){status.textContent="Ligação não confirmada. Não repetir automaticamente.";if(action==="status")login.hidden=false;}}finally{enable(false);}
  }
  function btn(parent,label,action,value){const b=node(parent,"button",label);b.type="button";b.onclick=()=>send(action,value);return b;}
  function render(){
   controls.replaceChildren();if(!info)return;
   if(["all","move","patrol","presets"].includes(kind)&&(allowed("move")||allowed("presets"))){
    node(controls,"h4","PTZ e presets");
    if(info.motor||info.motor_mode==="experimental"){
     if(info.motor_mode==="experimental")node(controls,"p","C610: movimento manual experimental. Confirma o efeito físico.");
     if(kind!=="presets"&&allowed("move")){
       const pad=node(controls,"div");pad.style.cssText="display:flex;flex-wrap:wrap;gap:4px;justify-content:center;margin:8px 0";
       for(const [v,label,icon] of [["left","← Esquerda","‹"],["up","↑ Cima","⌃"],["down","↓ Baixo","⌄"],["right","Direita →","›"]]){
         const b=btn(pad,icon,"move",v);b.setAttribute("aria-label",label);b.title=label;b.style.cssText="width:52px;min-width:40px;height:40px;padding:0;text-align:center;font-size:23px;font-weight:bold";
       }
     }
     if(allowed("presets"))for(const p of info.presets||[])btn(controls,"Preset: "+p.name,"preset",p.id);
     if(allowed("presets")&&info.preset_supported){const add=node(controls,"button","Guardar posição atual");add.type="button";add.onclick=()=>{const name=prompt("Nome da posição (até 32 caracteres, letras sem acentos, números, espaços, _ ou -)");if(name&&/^[A-Za-z0-9 _-]{1,32}$/.test(name))send("preset_add",name);};}
    }else node(controls,"p","Motor não confirmado pelo protocolo.");
   }
   if(["all","light"].includes(kind)&&allowed("light")){node(controls,"h4","Iluminação");if(typeof info.light==="boolean")btn(controls,info.light?"Desligar luz branca":"Ligar luz branca","light",!info.light);else node(controls,"p","Luz branca não confirmada.");}
   if(["all","patrol"].includes(kind)&&allowed("patrol")){node(controls,"h4","Rondas");if(info.patrol){node(controls,"p","Estado: "+info.patrol);if(info.patrol!=="idle")btn(controls,"Parar ronda nativa","patrol",false);else if((info.presets||[]).length>=2)btn(controls,"Iniciar ronda nativa existente","patrol",true);else node(controls,"p","São necessários presets configurados na câmara.");}else node(controls,"p","Ronda nativa não confirmada.");}
   if(["all","tracking"].includes(kind)&&(allowed("person")||allowed("tracking"))){node(controls,"h4","Presença e seguimento PTZ");for(const [k,t] of [["person","Deteção de pessoas"],["tracking","Seguimento automático"]]){if(!allowed(k))continue;if(typeof info[k]==="boolean")btn(controls,(info[k]?"Desligar ":"Ligar ")+t,k,!info[k]);else node(controls,"p",t+" não confirmado.");}}
   if(["all","sound"].includes(kind)&&(allowed("sound")||allowed("microphone"))){node(controls,"h4","Áudio físico");for(const [k,t] of [["speaker","Altifalante"],["microphone","Microfone"]]){if(!allowed(k==="speaker"?"sound":"microphone"))continue;const v=info.audio?.[k];if(Number.isInteger(v)){const l=node(controls,"label",t+" (0–100) "),n=node(l,"input");n.type="number";n.min=0;n.max=100;n.step=1;n.value=String(v);const b=node(l,"button","Aplicar");b.onclick=()=>{if(n.checkValidity()&&n.value!=="")send(k,Number(n.value));};}else node(controls,"p",t+" não confirmado.");}if(allowed("sound"))for(const s of info.sounds||[])btn(controls,s.name,"quick_sound",s.id);node(controls,"p","Sons existentes na câmara, se anunciados. Voz bidirecional e biblioteca de sons externa ainda não implementadas.");}
  }
  probe.onclick=()=>send("probe",null,true);
  refresh.onclick=()=>send("probe",null);
  forget.onclick=()=>{if(confirm("Remover as credenciais guardadas e desligar a autorização desta câmara?"))send("disconnect");};
  void send("status");
 };
})();
