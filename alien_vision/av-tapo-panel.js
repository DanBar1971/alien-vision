/* Native Tapo panel. Password is kept only in the open form, never localStorage. */
(() => {
 "use strict";
 const root=new URL("../",document.currentScript.src);
 const node=(parent,tag,text="")=>{const el=document.createElement(tag);el.textContent=text;parent.append(el);return el;};
 window.avTapoPanel=function(parent,camera,kind="all",valid=()=>parent.isConnected,onBusy=()=>{}){
  const panel=node(parent,"section");panel.className="av-direct";
  node(panel,"h3","ALIEN TAPO NATIVE — "+camera);
  node(panel,"p","Ligação local HTTPS 443, sem Home Assistant. Introduz as credenciais de controlo da câmara (não o hash do vídeo). Para câmaras Tapo Direct pode ser necessário admin e a palavra-passe da conta Tapo; outros modelos aceitam a conta local da câmara. As credenciais ficam só neste formulário, até o fechares.");
  const ul=node(panel,"label","Utilizador "),user=node(ul,"input");user.value="admin";user.autocomplete="off";user.maxLength=128;
  const pl=node(panel,"label","Palavra-passe "),password=node(pl,"input");password.type="password";password.autocomplete="new-password";password.maxLength=256;
  const status=node(panel,"p","Nenhum pedido enviado.");status.setAttribute("role","status");
  const probe=node(panel,"button","Autenticar e consultar capacidades"),controls=node(panel,"div");
  let busy=false,info=null;
  const messages={busy:"Outro pedido em execução.",cooldown:"Aguarda antes de repetir a autenticação.",failed:"Não foi possível autenticar ou completar o pedido. Não repetir automaticamente; verifica as credenciais e se a câmara está acordada.",unsupported:"Esta capacidade não foi confirmada pela câmara.",blocked:"Comando recusado: verifica ronda, seguimento, privacidade ou presets.",accepted:"Comando aceite pela câmara. Confirma o efeito físico no vídeo."};
  function enable(flag){busy=flag;onBusy(flag);for(const b of panel.querySelectorAll("button,input,select"))b.disabled=flag;}
  async function send(action,value){
   if(busy||!valid()||!user.value||!password.value)return;
   if(action!=="probe"&&!confirm("Executar "+action+" em "+camera+"? Confirma que não existe outro controlo ou ronda em conflito."))return;
   enable(true);status.textContent="A comunicar diretamente com a câmara…";
   try{
    const r=await fetch(new URL("api/alien-vision/tapo-native",root),{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Content-Type":"application/json","X-CSRF-Token":"1"},body:JSON.stringify({camera,user:user.value,password:password.value,action,value,confirmed:true}),signal:AbortSignal.timeout(60000)});
    const d=await r.json();if(!valid())return;
    if(!r.ok){status.textContent=d.message||"Pedido recusado.";return;}
    if(d.status==="authenticated"){info=d;status.textContent="Autenticado localmente · "+(d.model||"modelo não identificado")+(d.firmware?" · firmware "+d.firmware:"")+(d.transport?" · "+d.transport:"");render();}
    else{status.textContent=messages[d.status]||"Resposta não confirmada.";if(d.status==="accepted"){info=null;controls.replaceChildren();node(controls,"p","Consulta novamente para atualizar o estado antes de outro comando.");}}
   }catch{if(valid())status.textContent="Ligação não confirmada. Não repetir automaticamente.";}finally{enable(false);}
  }
  function btn(parent,label,action,value){const b=node(parent,"button",label);b.type="button";b.onclick=()=>send(action,value);return b;}
  function render(){
   controls.replaceChildren();if(!info)return;
   if(["all","move","patrol"].includes(kind)){
    node(controls,"h4","PTZ e presets");if(info.motor){for(const [v,t] of [["left","← Esquerda"],["up","↑ Cima"],["down","↓ Baixo"],["right","Direita →"]])btn(controls,t,"move",v);for(const p of info.presets||[])btn(controls,"Preset: "+p.name,"preset",p.id);}else node(controls,"p","Motor não confirmado pelo protocolo.");
   }
   if(["all","light"].includes(kind)){node(controls,"h4","Iluminação");if(typeof info.light==="boolean")btn(controls,info.light?"Desligar luz branca forçada":"Ligar luz branca forçada","light",!info.light);else node(controls,"p","Luz branca não confirmada.");}
   if(["all","patrol"].includes(kind)){node(controls,"h4","Rondas");if(info.patrol){node(controls,"p","Estado: "+info.patrol);if(info.patrol!=="idle")btn(controls,"Parar ronda nativa","patrol",false);else if((info.presets||[]).length>=2)btn(controls,"Iniciar ronda nativa existente","patrol",true);else node(controls,"p","São necessários presets configurados na câmara.");}else node(controls,"p","Ronda nativa não confirmada.");}
   if(["all","sound"].includes(kind)){node(controls,"h4","Áudio físico");for(const [k,t] of [["speaker","Altifalante"],["microphone","Microfone"]]){const v=info.audio?.[k];if(Number.isInteger(v)){const l=node(controls,"label",t+" (0–100) "),n=node(l,"input");n.type="number";n.min=0;n.max=100;n.step=1;n.value=String(v);const b=node(l,"button","Aplicar");b.onclick=()=>{if(n.checkValidity()&&n.value!=="")send(k,Number(n.value));};}else node(controls,"p",t+" não confirmado.");}node(controls,"p","Reprodução de sons e comunicação bidirecional Tapo não implementadas nesta revisão.");}
  }
  probe.type="button";probe.onclick=()=>send("probe",null);
  const forget=node(panel,"button","Limpar credenciais");forget.type="button";forget.onclick=()=>{password.value="";info=null;controls.replaceChildren();status.textContent="Credenciais limpas.";};
 };
})();
