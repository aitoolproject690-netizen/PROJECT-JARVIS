const $=id=>document.getElementById(id);
let pendingPreview=null;
let sending=false;

async function api(path, options={}) {
  const token=localStorage.getItem("jarvis_token")||"";
  const headers={"Content-Type":"application/json",...(token?{"X-JARVIS-Token":token}:{}),...(options.headers||{})};
  const res=await fetch(path,{...options,headers});
  const data=await res.json().catch(()=>({detail:res.statusText}));
  if(!res.ok) throw new Error(data.detail||"Request failed");
  return data;
}
function addMessage(role,text){
  const log=$("chatLog");
  if(!log){const fallback=$("reply");if(fallback)fallback.textContent=text;return;}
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
function say(text){
  addMessage("assistant",text);
  if(window.JarvisNative?.speak) window.JarvisNative.speak(String(text));
  else if("speechSynthesis" in window){
    speechSynthesis.cancel();
    speechSynthesis.speak(new SpeechSynthesisUtterance(String(text)));
  }
}
async function health(){
  try{$("status").textContent="Online";$("status").style.color="#65dfaa";await api("/health");}
  catch{$("status").textContent="Offline";$("status").style.color="#f2c879";}
}
async function sendCommand(){
  const input=$("command");
  const text=input.value.trim();
  if(!text||sending)return;
  sending=true;
  $("send").disabled=true;
  $("preview").classList.add("hidden");
  pendingPreview=null;
  addMessage("user",text);
  input.value="";
  try{
    const r=await api("/assistant/command",{method:"POST",body:JSON.stringify({text})});
    if(r.intent==="show_ledger"){
      $("customer").value=r.customer_name;
      say(r.message||("Opening account for "+r.customer_name+"."));
      await showLedger();
      return;
    }
    if(r.intent==="ledger_preview"){
      pendingPreview=r;
      $("preview").classList.remove("hidden");
      $("preview").innerHTML="<strong>Confirm this entry?</strong><p>"+
        escapeHtml(r.customer_name)+" · ₹"+escapeHtml(r.amount_rupees)+" · "+
        (r.entry_type==="credit"?"Udhar":"Payment")+
        "</p><button id=\"confirmEntry\" class=\"primary\">Confirm and save</button> "+
        "<button id=\"cancelEntry\">Cancel</button>";
      $("confirmEntry").onclick=confirmEntry;
      $("cancelEntry").onclick=()=>{
        $("preview").classList.add("hidden");
        pendingPreview=null;
        say("Entry cancel kar di. Khate mein koi badlav nahi hua.");
      };
      say("Khata entry ka preview taiyaar hai. Confirm button dabaye bina kuch save nahi hoga.");
      return;
    }
    if(r.intent==="chat"){
      say(r.message||"Haan bhai, bolo.");
      return;
    }
    const ai=await api("/assistant/chat",{method:"POST",body:JSON.stringify({message:text})});
    say(ai.reply||r.message||"Command received.");
  }catch(e){say("JARVIS: "+e.message);}
  finally{
    sending=false;
    $("send").disabled=false;
    input.focus();
  }
}
function escapeHtml(s){
  return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}
async function confirmEntry(){
  if(!pendingPreview)return;
  const entry=pendingPreview;
  $("confirmEntry").disabled=true;
  try{
    const r=await api("/assistant/confirm-ledger",{method:"POST",body:JSON.stringify({
      customer_name:entry.customer_name,
      amount_rupees:entry.amount_rupees,
      entry_type:entry.entry_type,
      note:"Voice/text command confirmed"
    })});
    pendingPreview=null;
    $("preview").classList.add("hidden");
    say("Khata update ho gaya. Naya baki ₹"+r.balance_rupees);
    $("customer").value=r.customer.name;
    await showLedger();
  }catch(e){
    say("Save nahi hua: "+e.message);
    if($("confirmEntry"))$("confirmEntry").disabled=false;
  }
}
async function showLedger(){
  const name=$("customer").value.trim();
  if(!name)return;
  try{
    const r=await api("/ledger/"+encodeURIComponent(name));
    $("ledger").innerHTML="<b>"+escapeHtml(r.customer.name)+"</b><p>Total udhar: ₹"+
      r.total_credit_rupees.toFixed(2)+" · Jama: ₹"+r.total_paid_rupees.toFixed(2)+
      " · Baaki: <b>₹"+r.balance_rupees.toFixed(2)+"</b></p>"+
      r.entries.map(e=>"<div>"+escapeHtml(e.created_at)+" · "+
        (e.entry_type==="credit"?"उधार":"जमा")+" ₹"+
        (e.amount_paise/100).toFixed(2)+" "+escapeHtml(e.note)+"</div>").join("");
  }catch(e){$("ledger").textContent=e.message;}
}
async function loadMemory(){
  try{
    const rows=await api("/memory");
    $("memoryList").innerHTML=rows.length?rows.map(m=>"<div><b>"+
      escapeHtml(m.category)+"</b>: "+escapeHtml(m.content)+
      " <button data-memory-id=\""+m.id+"\">Delete</button></div>").join(""):"No saved notes.";
    $("memoryList").querySelectorAll("button[data-memory-id]").forEach(b=>b.onclick=async()=>{
      await api("/memory/"+b.dataset.memoryId,{method:"DELETE"});
      await loadMemory();
    });
  }catch(e){$("memoryList").textContent=e.message;}
}
$("send").onclick=sendCommand;
$("command").addEventListener("keydown",e=>{
  if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();sendCommand();}
});
$("showLedger").onclick=showLedger;
$("clearConversation").onclick=async()=>{
  try{
    await api("/assistant/conversation/clear",{method:"POST",body:JSON.stringify({})});
    $("chatLog").replaceChildren();
    say("Pichhli chat ka context clear kar diya.");
  }catch(e){say("Chat context clear nahi hua: "+e.message);}
};
$("saveToken").onclick=()=>{
  localStorage.setItem("jarvis_token",$("token").value);
  $("token").value="";
  say("Token is browser mein save kar diya.");
  health();
};
$("saveMemory").onclick=async()=>{
  const content=$("memoryContent").value.trim();
  if(!content)return;
  try{
    await api("/memory",{method:"POST",body:JSON.stringify({
      category:$("memoryCategory").value.trim()||"note",content
    })});
    $("memoryContent").value="";
    await loadMemory();
    say("Memory save ho gayi.");
  }catch(e){say("Memory save nahi hui: "+e.message);}
};
$("waShare").onclick=()=>{
  const text=$("waText").value;
  if(window.JarvisNative?.shareWhatsApp)window.JarvisNative.shareWhatsApp(text);
  else window.open("https://wa.me/?text="+encodeURIComponent(text),"_blank");
};
$("dial").onclick=()=>{
  const p=$("phone").value.replace(/[^+\d]/g,"");
  if(!p)return;
  if(window.JarvisNative?.dial)window.JarvisNative.dial(p);
  else location.href="tel:"+p;
};
$("camera").onchange=e=>{
  const f=e.target.files?.[0];
  if(!f)return;
  $("photo").src=URL.createObjectURL(f);
  $("photo").classList.remove("hidden");
};
window.onJarvisSpeechResult=text=>{
  $("command").value=String(text||"");
  if(text)sendCommand();
};
$("mic").onclick=()=>{
  if(window.JarvisNative?.startListening){say("Haan bhai, bol.");window.JarvisNative.startListening();return;}
  const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!SR){say("Is browser mein voice recognition supported nahi. Type karke bhejo.");return;}
  const rec=new SR();
  rec.lang="hi-IN";
  rec.interimResults=false;
  rec.onresult=e=>{$("command").value=e.results[0][0].transcript;sendCommand();};
  rec.onerror=()=>say("Microphone ya speech recognition permission check karo.");
  rec.start();
};
if("serviceWorker" in navigator){
  window.addEventListener("load",()=>navigator.serviceWorker.register("/sw.js").catch(()=>{}));
}
health();
loadMemory();
setInterval(health,20000);
