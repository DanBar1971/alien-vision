/* Native IPC configuration for explicitly associated cameras. No automatic physical writes. */
(()=>{
"use strict";
const root=new URL("../",document.currentScript.src);
const node=(p,t,text="")=>{const e=document.createElement(t);e.textContent=text;p.append(e);return e;};
window.avVendorPanel=function(parent,camera,vendor,valid=()=>parent.isConnected,onBusy=()=>{},onChanged=()=>{}){
 const panel=node(parent,"section");panel.className="av-direct";panel.style.cssText="padding:10px;max-width:100%;margin:8px 0;border:1px solid #53666a;border-radius:8px";
 node(panel,"h3",vendor==="tuya"?"ALIEN TUYA NATIVE — "+camera:"ALIEN XIAOMI NATIVE — "+camera);
 const note=node(panel,"p","A consultar autorização guardada…");note.setAttribute("role","status");
 const config=node(panel,"div"),controls=node(panel,"div"),tools=node(panel,"div");
 let info=null,busy=false;
 const messages={busy:"Outro controlo físico em execução.",cooldown:"Aguarda antes de repetir.",failed:"Não foi possível autenticar ou consultar. Verifica as credenciais, IP e protocolo.",unsupported:"Modelo, protocolo ou função não suportado.",blocked:"Movimento bloqueado pelo perfil, ronda ou seguimento configurado.",identity_mismatch:"Modelo ou endereço não corresponde ao dispositivo na conta Xiaomi.",token_missing:"Conta Xiaomi não disponível na configuração ativa do go2rtc.",unconfirmed:"Comando não confirmado. Não repetir automaticamente.",confirmed:"Valor lido de volta e confirmado pela câmara.",conflict:"O valor mudou entretanto. Consulta o valor atual antes de alterar.",accepted:"Comando entregue ao transporte. Confirma o movimento no vídeo."};
 function button(p,label,fn){const b=node(p,"button",label);b.type="button";b.onclick=fn;return b;}
 function input(p,label,type="text"){const l=node(p,"label",label+" "),i=node(l,"input");i.type=type;i.setAttribute("aria-label",label);i.autocomplete="off";i.style.cssText="background:#202020!important;color:#fff!important;-webkit-text-fill-color:#fff!important;caret-color:white;border:1px solid #777;border-radius:4px;padding:8px;max-width:100%;color-scheme:dark";return i;}
 function enable(flag){busy=flag;onBusy(flag);for(const b of panel.querySelectorAll("button,input,select"))b.disabled=flag;}
 function render(d){
  info=d;config.replaceChildren();controls.replaceChildren();tools.replaceChildren();
  if(vendor==="tuya"){
    if(d.host)node(config,"p","IP associado: "+d.host+" · LAN 6668");
    if(d.status==="setup_required"||d.status==="disconnected"){
      node(config,"p","Usa o Device ID e a Local Key do equipamento em TinyTuya. As credenciais são guardadas cifradas no NVR depois da leitura autenticada. Não é a password do vídeo.");
      const device=input(config,"Device ID"),key=input(config,"Local Key","password");device.maxLength=64;key.maxLength=16;
      const l=node(config,"label","Versão Tuya "),version=node(l,"select");version.setAttribute("aria-label","Versão Tuya");
      for(const v of ["3.1","3.2","3.3","3.4","3.5"])version.add(new Option(v,v));version.value="3.3";
      button(config,"Autenticar e ler capacidades Tuya",()=>{if(!device.value.trim()||key.value.length!==16){note.textContent="Introduz Device ID e Local Key de 16 caracteres.";return;}void send("probe",{device:device.value.trim(),key:key.value,version:version.value});key.value="";});
    }else if(d.status==="ready"||d.status==="authenticated"||d.status==="confirmed"||d.fields){
      node(controls,"p",d.cached?"Última leitura guardada; atualiza para obter valores atuais.":"DPs lidos do dispositivo. Os nomes são sugestões da tabela IPC padrão; confirma o mapeamento do modelo antes de escrever.");
      const mapLabel=node(controls,"label"),map=node(mapLabel,"input");map.type="checkbox";map.setAttribute("aria-label","Confirmo o mapeamento IPC deste modelo");mapLabel.append(document.createTextNode(" Confirmo o mapeamento IPC deste modelo"));
      for(const f of d.fields||[]){
        const row=node(controls,"div");row.style.cssText="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0";
        const l=node(row,"label",f.label+" · DP "+f.id+" ");
        if(!f.editable){node(l,"span",String(f.value)+" (só leitura)");continue;}
        const i=node(l,"select");i.setAttribute("aria-label",f.label);
        const options=f.kind==="bool"?{"true":"Ligado","false":"Desligado"}:f.options||{};
        for(const [k,v] of Object.entries(options))i.add(new Option(v,k));i.value=String(f.value);
        button(row,"Aplicar",()=>{if(!map.checked){note.textContent="Confirma primeiro que os DPs correspondem ao modelo da câmara.";return;}const value=f.kind==="bool"?i.value==="true":i.value;if(Object.is(value,f.value))return;if(!confirm("Alterar "+f.label+" nesta câmara?"))return;void send("write",{dp:f.id,value,expected:f.value,mapping_confirmed:true});});
      }
      node(controls,"p",(d.datapoints||[]).length+" DPs anunciados: "+(d.datapoints||[]).join(", ")+". Outros DPs não são escritos.");
      node(controls,"p","Volume apresentado sem alteração até confirmar a escala do modelo. Áudio bidirecional depende do backchannel do vídeo; PTZ Tuya não incluído nesta versão.");
      button(tools,"Atualizar capacidades Tuya",()=>void send("probe"));
      button(tools,"Remover credenciais guardadas",()=>{if(confirm("Remover as credenciais desta câmara?"))void send("disconnect");});
    }
  }else{
    node(config,"p","Modelo do stream: "+(d.model||"por identificar")+" · controlo MISS/CS2, sem abrir outro vídeo.");
    node(config,"p","A sessão física usa a rede local. A Xiaomi requer Internet para obter chaves de sessão e reutiliza a conta go2rtc. O controlo nativo é apenas manual.");
    if(d.supported===false){node(config,"p","Este modelo não consta da lista de movimentos CS2 verificados no projeto de referência. Usa a integração HA ou ONVIF compatível.");return;}
    if(d.token_available===false){node(config,"p","Conta Xiaomi não encontrada na configuração ativa do go2rtc. Não introduzas a password aqui; configura a conta no go2rtc.");return;}
    if(d.manual_allowed===false){node(config,"p","Movimento indisponível: câmara fixa, movimento desativado ou automatismo ONVIF/ronda configurado.");return;}
    if(d.status==="ready"||d.status==="authenticated"){
      const bar=node(controls,"div");bar.style.cssText="display:flex;flex-wrap:wrap;gap:4px;margin:10px 0";
      for(const [v,label,icon] of [["left","Esquerda","‹"],["up","Cima","⌃"],["down","Baixo","⌄"],["right","Direita","›"]]){
        const b=button(bar,icon,()=>void send("move",{direction:v}));b.setAttribute("aria-label",label);b.title=label;b.style.cssText="width:48px;height:40px;padding:0;text-align:center;font-size:23px;font-weight:bold";
      }
      node(controls,"p","Um passo por clique; não há confirmação repetida nem repetição automática.");
      button(tools,"Remover autorização Xiaomi",()=>{if(confirm("Remover autorização de movimento nativo?"))void send("disconnect");});
    }else{
      const l=node(config,"label"),i=node(l,"input");i.type="checkbox";i.setAttribute("aria-label","Ronda e seguimento desativados");l.append(document.createTextNode(" Confirmei que a ronda e o seguimento automáticos da câmara estão desativados."));
      button(config,"Autorizar e testar ligação Xiaomi",()=>{if(!i.checked){note.textContent="Confirma primeiro os automatismos desativados.";return;}void send("probe",{manual_only:true});});
      node(config,"p","O teste consulta a conta e autentica uma sessão local sem enviar movimentos.");
    }
  }
 }
 async function send(action,extra={}){
  if(busy||!valid())return;enable(true);note.textContent=action==="status"?"A consultar autorização…":"A comunicar com o controlador…";
  try{
    const r=await fetch(new URL("api/alien-vision/vendor-native",root),{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Content-Type":"application/json","X-CSRF-Token":"1"},body:JSON.stringify({camera,vendor,action,confirmed:true,...extra}),signal:AbortSignal.timeout(60000)});
    const d=await r.json();if(!valid())return;
    if(!r.ok){note.textContent=d.message||"Pedido recusado.";return;}
    if(action==="status"){render(d);note.textContent=d.status==="ready"?"Autorização guardada.":d.status==="setup_required"?"Ainda não autorizado.":messages[d.status]||"Estado consultado.";return;}
    if(d.status==="authenticated"){
      if(d.save_failed){note.textContent="Autenticado, mas não foi possível guardar a autorização.";return;}
      render({...info,...d,cached:false,status:"authenticated",directions:["left","up","down","right"]});note.textContent="Ligação autenticada e autorização guardada.";onChanged();return;
    }
    if(d.status==="disconnected"){render({...info,status:"setup_required",fields:[],datapoints:[],cached:false});note.textContent="Autorização removida.";onChanged();return;}
    if(d.fields)render({...info,...d,cached:false,status:"ready"});
    note.textContent=messages[d.status]||"Resposta não confirmada.";
  }catch{if(valid())note.textContent="Ligação não confirmada. Não repetir automaticamente.";}finally{enable(false);}
 }
 void send("status");
 return {refresh:()=>send("status")};
};
})();
