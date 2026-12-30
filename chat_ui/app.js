'use strict';
const $=selector=>document.querySelector(selector);
const field=$('textarea'), scrollArea=$('#scroll');
let chat, busy=false;
function el(tag,text,parent,cls=''){
  const node=document.createElement(tag);
  node.className=cls;
  node.textContent=text;
  parent.append(node);
  return node;
}
async function api(op,extra={}){
  const response=await fetch('/api',{method:'POST',headers:{
    'Content-Type':'application/json','X-Julius':$('meta[name=token]').content
  },body:JSON.stringify({op,...extra})});
  const data=await response.json();
  if(!response.ok) throw Error(data.error||'Please reopen the chat from your local server.');
  return data;
}
async function perform(fn){
  if(busy)return;
  busy=true;
  $('#error').textContent='';
  $('#send').disabled=true;
  field.readOnly=true;
  try{await fn();}
  catch(e){$('#error').textContent=e.message;}
  finally{busy=false;field.readOnly=false;$('#send').disabled=false;}
}
function suggestions(t){
  if(!t)return ['Conversation help','English help','Concept help'];
  if(t.status==='ambiguous')return ['Cancel','Show conversation context'];
  if(t.kind==='Quantity')return ['Why?','Show conversation context','Undo last change'];
  if(t.kind==='Prediction'||t.kind==='Uncertain')return ['Why?','Show examples','Show patterns'];
  if(t.kind==='Pattern'&&t.text.includes('numeric pattern'))return ['Show examples','Conversation help'];
  if(['Arithmetic','Quantity','Time','Duration comparison','Perspective','Location','Ordering','Pattern','Contents','Fit constraint','Tone','Request','Selection','Causal reasoning'].includes(t.kind))return ['Why?','English help'];
  if(t.kind==='Concept')return ['Why?','Concepts','Concept help'];
  if(t.kind==='Interpretation')return ['Why?','Clear context','Language help'];
  if(t.kind==='Vocabulary'||t.kind==='Dictionary')return ['Vocabulary','Language help'];
  if(t.kind==='Investigation')return t.text.includes('Reply yes')?['Yes','No','Why?']:['Why?','Repair the pump'];
  if(t.kind==='Exploration')return ['0','1','Why?','Cancel'];
  if(t.kind==='Learning')return ['Ask another','Show memory'];
  if(t.message.toLowerCase().includes('nova is a robot'))return ['Every robot is a machine.','Tell me about Nova'];
  if(t.message.toLowerCase().includes('every robot'))return ['Is Nova a machine?','Show memory'];
  if(t.kind==='Unknown'||t.kind==='Clarification')return ['Help','Show memory'];
  return ['Why?','Show memory','Help'];
}
async function render(data){
  chat=data;
  $('#title').textContent=chat.title;
  $('#welcome').hidden=chat.turns.length>0;
  $('#log').textContent='';
  for(const turn of chat.turns){
    el('article',turn.message,$('#log'),'user');
    const node=el('article','',$('#log'),'answer');
    el('b','IX-Julius  /  '+turn.kind,node);
    node.append(document.createTextNode(turn.text));
    if(turn.status)el('span',turn.status.replaceAll('_',' '),node,'status');
    if(turn.evidence?.length){
      const details=el('details','',node,'evidence');
      el('summary','Supporting evidence',details);
      const entries=el('ul','',details);
      for(const entry of turn.evidence)el('li',entry,entries);
    }
  }
  $('#quick').textContent='';
  for(const s of suggestions(chat.turns[chat.turns.length-1]))el('button',s,$('#quick')).onclick=()=>send(s);
  scrollArea.scrollTop=chat.turns.length?scrollArea.scrollHeight:0;
  $('aside').classList.remove('open');
  const summaries=await api('list');
  $('nav').textContent='';
  for(const c of summaries){
    const b=el('button',c.title,$('nav'),c.id===chat.id?'active':'');
    b.onclick=()=>perform(async()=>{field.value='';await render(await api('get',{id:c.id}));});
  }
}
function send(text){
  if(!text.trim()||!chat)return;
  perform(async()=>{
    const result=await api('send',{id:chat.id,revision:chat.turns.length,text});
    field.value='';
    await render(result);
    field.focus();
  });
}
async function openLatest(){
  const list=await api('list');
  await render(list.length?await api('get',{id:list[0].id}):await api('new'));
}
$('#new').onclick=()=>perform(async()=>{field.value='';await render(await api('new'));});
$('#menu').onclick=()=>$('aside').classList.add('open');
$('#close').onclick=()=>$('aside').classList.remove('open');
$('#guide').onclick=()=>send('Conversation help');
$('#delete').onclick=()=>perform(async()=>{
  if(chat&&confirm('Delete this conversation and its local memory?')){
    await api('delete',{id:chat.id,revision:chat.turns.length});
    field.value='';await openLatest();
  }
});
for(const btn of document.querySelectorAll('[data-start]'))btn.onclick=()=>send(btn.dataset.start);
$('form').onsubmit=e=>{e.preventDefault();send(field.value);};
field.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();send(field.value);}};
document.onkeydown=e=>{if(e.key==='Escape')$('aside').classList.remove('open');};
// A static field of tilted, interlaced loops. All graphics render locally.
const ctx=$('canvas').getContext('2d');
ctx.translate(275,170);
const halo=ctx.createRadialGradient(0,0,10,0,0,165);
halo.addColorStop(0,'#103d42');halo.addColorStop(1,'#0b101600');
ctx.fillStyle=halo;ctx.fillRect(-180,-170,360,340);
for(let i=0;i<44;i++){
  const a=i*Math.PI/44;
  ctx.beginPath();
  for(let j=0;j<=140;j++){
    const t=j*Math.PI/70,r=113+22*Math.cos(3*t+a*4);
    const x=r*Math.cos(t),y=r*Math.sin(t)*.52;
    const u=x*Math.cos(a)-y*Math.sin(a),v=x*Math.sin(a)+y*Math.cos(a);
    ctx.lineTo(u,v);
    if(j===37||j===81){ctx.fillStyle='#bcf9ea';ctx.fillRect(u-2,v-2,4,4);}
  }
  ctx.strokeStyle='hsla('+(166+i*1.1)+',80%,70%,.49)';ctx.lineWidth=1.35;ctx.stroke();
}
perform(openLatest);
