const $=id=>document.getElementById(id);
let sending=false;
let pendingPreview=null;
let voiceMode=false;
let wakeWordActive=Boolean(window.JarvisNative?.isWakeWordEnabled?.());
let pendingActionResolve=null;

async function api(path,options={}){
  const token=localStorage.getItem("jarvis_token")||"";
  const headers={"Content-Type":"application/json",...(token?{"X-JARVIS-Token":token}:{}),...(options.headers||{})};
  const response=await fetch(path,{...options,headers});
  const data=await response.json().catch(()=>({detail:response.statusText}));
  if(!response.ok)throw new Error(data.detail||"Request failed");
  return data;
}
function addMessage(role,text){
  const log=$("chatLog");
  const bubble=document.createElement("div");
  bubble.className="message "+role;
  const label=document.createElement("span");
  label.className="message-label";
  label.textContent=role==="user"?"YOU":"JARVIS";
  const body=document.createElement("p");
  body.textContent=String(text??"");
  bubble.append(label,body);
  log.append(bubble);
  log.scrollTop=log.scrollHeight;
}
function setVoiceState(state){
  const button=$("mic");
  button.classList.toggle("listening",state==="listening");
  button.classList.toggle("speaking",state==="speaking");
  if(state==="listening")$("voiceState").textContent="Sun raha hoon…";
  else if(state==="speaking")$("voiceState").textContent="JARVIS bol raha hai…";
  else if(voiceMode)$("voiceState").textContent="Voice conversation on · tap to stop";
  else if(wakeWordActive)$("voiceState").textContent="Wake word standby · say “Hey JARVIS”";
  else $("voiceState").textContent="Tap to talk";
}
function startListening(){
  if(!voiceMode||sending)return;
  setVoiceState("listening");
  if(window.JarvisNative?.startListening)window.JarvisNative.startListening();
  else{
    const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
    if(!SR){voiceMode=false;setVoiceState("idle");say("Is browser mein voice recognition available nahi hai.");return;}
    const rec=new SR();rec.lang="hi-IN";rec.interimResults=false;
    rec.onresult=e=>sendRecognizedText(e.results[0][0].transcript);
    rec.onerror=()=>{if(voiceMode)setTimeout(startListening,700);};
    rec.start();
  }
}
function say(text){
  const value=String(text??"");
  addMessage("assistant",value);
  if(window.JarvisNative?.speak){
    setVoiceState("speaking");
    window.JarvisNative.speak(value);
  }else if("speechSynthesis"in window){
    speechSynthesis.cancel();
    const utterance=new SpeechSynthesisUtterance(value);
    utterance.lang=/[\u0900-\u097f]/.test(value)?"hi-IN":"en-IN";
    utterance.onend=()=>window.onJarvisSpeechFinished();
    speechSynthesis.speak(utterance);
  }else{
    setVoiceState("idle");
    if(voiceMode)setTimeout(startListening,500);
  }
}
window.onJarvisSpeechFinished=()=>{
  setVoiceState("idle");
  if(voiceMode&&!sending)setTimeout(startListening,350);
  else if(wakeWordActive&&!sending)setTimeout(()=>window.JarvisNative?.resumeWakeWord?.(),650);
};
window.onJarvisWakeWordDetected=()=>{
  voiceMode=false;
  setVoiceState("listening");
  addMessage("assistant","Haan bhai, bolo.");
};
window.onJarvisWakeWordStatus=(active,message)=>{
  wakeWordActive=Boolean(active);
  const button=$("wakeWordToggle");
  if(button)button.textContent=wakeWordActive?"Turn off Hey JARVIS":"Enable Hey JARVIS";
  const status=$("wakeWordStatus");
  if(status)status.textContent=String(message|| (wakeWordActive?"Wake word standby on.":"Wake word off."));
  if(!wakeWordActive&&!voiceMode)setVoiceState("idle");
  else if(wakeWordActive&&!voiceMode)setVoiceState("idle");
};
window.onJarvisSpeechError=message=>{
  const detail=String(message||"Awaaz samajh nahi aayi. Dobara bolna.");
  addMessage("assistant",detail);
  if(/permission|not available|network/i.test(detail)){
    voiceMode=false;
    setVoiceState("idle");
    if(wakeWordActive&&!sending)setTimeout(()=>window.JarvisNative?.resumeWakeWord?.(),900);
    return;
  }
  setVoiceState("idle");
  if(voiceMode&&!sending)setTimeout(startListening,700);
  else if(wakeWordActive&&!sending)setTimeout(()=>window.JarvisNative?.resumeWakeWord?.(),650);
};
async function health(){
  try{
    const data=await api("/health");
    $("status").textContent="Online";
    $("statusDot").classList.add("online");
    $("aiMode").textContent=data.gemini_configured?"Gemini connected":"Local AI fallback";
  }catch{
    $("status").textContent="Offline";
    $("statusDot").classList.remove("online");
    $("aiMode").textContent="Backend offline";
  }
}
function escapeHtml(value){
  return String(value).replace(/[&<>"']/g,ch=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
}
function nativeAction(action,args={}){
  return new Promise(resolve=>{
    if(!window.JarvisNative?.executeAction){resolve({ok:false,message:"Native Android controls app ke andar available nahi hain."});return;}
    pendingActionResolve=resolve;
    window.JarvisNative.executeAction(action,JSON.stringify(args),"onJarvisActionResult");
  });
}
window.onJarvisActionResult=(ok,message)=>{
  if(pendingActionResolve){pendingActionResolve({ok:Boolean(ok),message:String(message||"")});pendingActionResolve=null;}
};
async function runAction(action,args){
  const result=await nativeAction(action,args);
  say(result.message|| (result.ok?"Kaam ho gaya.":"Kaam nahi ho paaya."));
}
async function sendRecognizedText(text){
  $("command").value=String(text||"");
  if(text)await sendCommand();
}
async function sendCommand(){
  const input=$("command");
  const text=input.value.trim();
  if(!text||sending)return;
  sending=true;
  $("send").disabled=true;
  addMessage("user",text);
  input.value="";
  try{
    const response=await api("/assistant/command",{method:"POST",body:JSON.stringify({text})});
    if(response.intent==="ledger_preview"){
      pendingPreview=response;
      $("preview").classList.remove("hidden");
      $("preview").innerHTML="<strong>Khata entry confirm karo?</strong><p>"+
        escapeHtml(response.customer_name)+" · ₹"+escapeHtml(response.amount_rupees)+" · "+
        (response.entry_type==="credit"?"Udhar":"Jama")+
        "</p><div class='preview-actions'><button id='confirmEntry' class='confirm-entry'>Save entry</button>"+
        "<button id='cancelEntry'>Cancel</button></div>";
      $("confirmEntry").onclick=confirmEntry;
      $("cancelEntry").onclick=()=>{
        pendingPreview=null;
        $("preview").classList.add("hidden");
        $("preview").replaceChildren();
        say("Entry cancel kar di. Khate mein koi badlav nahi hua.");
      };
      say("Khata entry ka preview taiyaar hai. Save karne se pehle details dekh lo.");
      return;
    }
    if(response.intent==="show_ledger"){
      $("customer").value=response.customer_name;
      say(response.message||"Customer ka khata settings mein khol raha hoon.");
      await showLedger();
      return;
    }
    if(response.intent==="device_action"){
      setVoiceState("speaking");
      const result=await nativeAction(response.action,response.arguments||{});
      say(result.message||response.message||"Action complete.");
      return;
    }
    if(response.intent==="chat"&&response.source==="gemini"){
      say(response.message||"Haan bhai, bolo.");
      return;
    }
    if(response.intent==="chat"&&response.message){
      say(response.message);
      return;
    }
    const answer=await api("/assistant/chat",{method:"POST",body:JSON.stringify({message:text})});
    say(answer.reply||"Is baar main jawab nahi bana paaya.");
  }catch(error){
    say("JARVIS: "+error.message);
  }finally{
    sending=false;
    $("send").disabled=false;
    if(voiceMode&&window.JarvisNative?.startListening){
      // TTS completion callback restarts listening when voice mode is enabled.
      setVoiceState("idle");
    }
    if(!voiceMode)input.focus();
  }
}
async function confirmEntry(){
  if(!pendingPreview)return;
  const entry=pendingPreview;
  $("confirmEntry").disabled=true;
  try{
    const result=await api("/assistant/confirm-ledger",{method:"POST",body:JSON.stringify({
      customer_name:entry.customer_name,
      amount_rupees:entry.amount_rupees,
      entry_type:entry.entry_type,
      note:"Voice command confirmed"
    })});
    pendingPreview=null;
    $("preview").classList.add("hidden");
    $("preview").replaceChildren();
    $("customer").value=result.customer.name;
    say("Khata update ho gaya. Naya baki ₹"+result.balance_rupees);
    await showLedger();
  }catch(error){
    say("Entry save nahi hui: "+error.message);
    if($("confirmEntry"))$("confirmEntry").disabled=false;
  }
}
async function showLedger(){
  const name=$("customer").value.trim();
  if(!name)return;
  try{
    const result=await api("/ledger/"+encodeURIComponent(name));
    $("ledger").innerHTML="<b>"+escapeHtml(result.customer.name)+"</b><p>Total udhar: ₹"+
      result.total_credit_rupees.toFixed(2)+" · Jama: ₹"+result.total_paid_rupees.toFixed(2)+
      " · Baaki: <b>₹"+result.balance_rupees.toFixed(2)+"</b></p>"+
      result.entries.map(entry=>"<div>"+escapeHtml(entry.created_at)+" · "+
      (entry.entry_type==="credit"?"उधार":"जमा")+" ₹"+(entry.amount_paise/100).toFixed(2)+
      " "+escapeHtml(entry.note)+"</div>").join("");
  }catch(error){$("ledger").textContent=error.message;}
}
async function loadMemory(){
  try{
    const rows=await api("/memory");
    $("memoryList").innerHTML=rows.length?rows.map(item=>"<div><b>"+escapeHtml(item.category)+
      "</b>: "+escapeHtml(item.content)+"</div>").join(""):"No saved notes.";
  }catch(error){$("memoryList").textContent=error.message;}
}
$("mic").onclick=()=>{
  voiceMode=!voiceMode;
  if(voiceMode){
    if(wakeWordActive){window.JarvisNative?.stopWakeWord?.();wakeWordActive=false;updateWakeWordButton("Wake word paused while manual voice mode is on.");}
    setVoiceState("listening");startListening();
  }else{
    if(window.JarvisNative?.stopListening)window.JarvisNative.stopListening();
    setVoiceState("idle");
  }
};
function updateWakeWordButton(message){
  const button=$("wakeWordToggle");
  if(button)button.textContent=wakeWordActive?"Turn off Hey JARVIS":"Enable Hey JARVIS";
  const status=$("wakeWordStatus");
  if(status)status.textContent=message||(wakeWordActive?"Standby on — phone listens locally for “Hey JARVIS”.":"Standby off.");
}
$("wakeWordToggle").onclick=()=>{
  if(!window.JarvisNative?.startWakeWord){say("Wake word feature sirf JARVIS Android app mein available hai.");return;}
  if(wakeWordActive){
    window.JarvisNative.stopWakeWord();
    wakeWordActive=false;
    updateWakeWordButton("Wake word off.");
  }else{
    voiceMode=false;
    window.JarvisNative.stopListening?.();
    wakeWordActive=true;
    updateWakeWordButton("Starting local wake word engine…");
    window.JarvisNative.startWakeWord();
  }
};
updateWakeWordButton(wakeWordActive?"Wake word standby on.":"Wake word off.");
$("send").onclick=sendCommand;
$("command").addEventListener("keydown",event=>{
  if(event.key==="Enter"){event.preventDefault();sendCommand();}
});
$("clearConversation").onclick=async()=>{
  try{
    await api("/assistant/conversation/clear",{method:"POST",body:JSON.stringify({})});
    $("chatLog").replaceChildren();
    say("Pichhli conversation clear kar di.");
  }catch(error){say("Chat clear nahi hui: "+error.message);}
};
$("saveToken").onclick=()=>{
  localStorage.setItem("jarvis_token",$("token").value);
  $("token").value="";
  say("API token is device par save kar diya.");
  health();
};
$("showLedger").onclick=showLedger;
$("saveMemory").onclick=async()=>{
  const content=$("memoryContent").value.trim();
  if(!content)return;
  try{
    await api("/memory",{method:"POST",body:JSON.stringify({
      category:$("memoryCategory").value.trim()||"note",content
    })});
    $("memoryContent").value="";
    await loadMemory();
    say("Note save ho gaya.");
  }catch(error){say("Note save nahi hua: "+error.message);}
};
document.querySelectorAll("[data-app]").forEach(button=>{
  button.onclick=()=>runAction("open_app",{app:button.dataset.app});
});
window.onJarvisSpeechResult=sendRecognizedText;
health();
loadMemory();
setInterval(health,30000);
