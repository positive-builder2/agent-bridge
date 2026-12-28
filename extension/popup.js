"use strict";
const $ = id => document.getElementById(id);
const base = "http://127.0.0.1:8765";
let current = null, screenshot = null;
function status(message, error = false) {
  $("status").textContent = message;
  $("status").classList.toggle("error", error);
}
function resetImage() {
  screenshot = null; $("shot").hidden = true; $("shot").removeAttribute("src");
  $("removeImage").hidden = true;
}
function enablePreview(active) {
  for (const id of ["share", "download", "image"]) $(id).disabled = !active;
}
async function active() {
  const [tab] = await chrome.tabs.query({active:true,currentWindow:true});
  if (!tab || !tab.id || !tab.url || !/^https?:\/\//i.test(tab.url)) throw Error("Choose an ordinary HTTP or HTTPS study page.");
  return tab;
}
function extract() {
  const selection = getSelection();
  const protectedSelector = "input,textarea,select,form,[contenteditable],script,style,noscript,[aria-hidden=true]";
  const safe = node => node && !(node.nodeType === 1 ? node : node.parentElement)?.closest(protectedSelector);
  let text = "";
  if (selection && !selection.isCollapsed && safe(selection.anchorNode) && safe(selection.focusNode)) {
    text = selection.toString().slice(0, 24000);
  } else {
    const root = document.querySelector("main,article,[role=main]") || document.body;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let node;
    const pieces = [];
    let size = 0;
    while ((node = walker.nextNode()) && size < 24000) {
      if (!safe(node) || !node.textContent.trim()) continue;
      const elem=node.parentElement;
      const style=getComputedStyle(elem);
      if (style.display==="none" || style.visibility==="hidden" || !elem.getClientRects().length) continue;
      const s=node.textContent.trim();
      pieces.push(s); size+=s.length+1;
    }
    text=pieces.join("\n").slice(0,24000);
  }
  return {title:document.title.slice(0,300), origin:location.origin, text};
}
$("preview").addEventListener("click", async () => {
  resetImage(); current = null; enablePreview(false);
  $("title").value = $("source").value = $("body").value = "";
  try {
    let tab = await active();
    const [result] = await chrome.scripting.executeScript({target:{tabId:tab.id},func:extract});
    if (!result?.result) throw Error("This page could not be read.");
    current={id:tab.id,windowId:tab.windowId,url:tab.url,...result.result};
    $("title").value=current.title; $("source").value=current.origin; $("body").value=current.text;
    enablePreview(true); status("Preview ready. Nothing sent.");
  } catch(e) {status(e.message,true);}
});
$("image").addEventListener("click", async () => {
  try {
    const tab = await active();
    if (!current || current.id!==tab.id || current.url!==tab.url)
      throw Error("Page changed. Preview again first.");
    // Browser only grants capture access after the user's explicit action.
    const image = await chrome.tabs.captureVisibleTab(tab.windowId,{format:"jpeg",quality:65});
    const after = await active();
    if (after.id!==current.id || after.url!==current.url) throw Error("Tab changed during capture. Preview again.");
    if (!image.startsWith("data:image/jpeg;base64,") || image.length>1600024)
      throw Error("Screenshot too large; try a smaller window.");
    screenshot=image; $("shot").src=image; $("shot").hidden=false; $("removeImage").hidden=false;
    status("Screenshot preview added. Review it before sharing.");
  } catch(e) {status(e.message,true);}
});
$("removeImage").addEventListener("click", resetImage);
$("save").addEventListener("click", async () => {
  const token=$("token").value.trim();
  if (token.length<32) {status("Enter the pairing code printed by the local bridge.",true);return;}
  await chrome.storage.local.set({pairingCode:token});status("Local pairing code saved.");
});
chrome.storage.local.get("pairingCode").then(x=>{$("token").value=x.pairingCode||"";});
async function send(path,payload) {
  const token = $("token").value.trim();
  if (token.length<32) throw Error("Enter your local pairing code.");
  const response=await fetch(base+path,{method:"POST",headers:{"Content-Type":"application/json","Authorization":"Bearer "+token},body:JSON.stringify(payload),signal:AbortSignal.timeout(5000),cache:"no-store"});
  if (!response.ok) throw Error(response.status===401?"Pairing code rejected. Use the current terminal code.":"Local bridge rejected the request ("+response.status+").");
  return response.json();
}
$("share").addEventListener("click", async () => {
  if (!current) return;
  $("share").disabled=true;
  try {
    const text=$("body").value.slice(0,24000);
    if (!text.trim()&&!screenshot) throw Error("There is no content to share.");
    await send("/snapshot",{title:current.title,origin:current.origin,text,image:screenshot});
    status("Shared. The latest preview is available for five minutes.");
  } catch(e) {status(e.message==="Failed to fetch"?"Local connector is not running or is unreachable.":e.message,true);}
  finally {$("share").disabled=false;}
});
$("clear").addEventListener("click",async()=>{
  try {await send("/clear",{});resetImage();current=null;$("title").value=$("source").value=$("body").value="";enablePreview(false);status("Shared snapshot revoked.");}
  catch(e){status(e.message,true);}
});
$("download").addEventListener("click",()=>{
  if(!current)return;
  const blob=new Blob([current.title+"\n"+current.origin+"\n\n"+$("body").value],{type:"text/plain"});
  const a=document.createElement("a");const url=URL.createObjectURL(blob);a.href=url;a.download="study-page.txt";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  status("Downloaded text for manual upload. No connector request made.");
});
