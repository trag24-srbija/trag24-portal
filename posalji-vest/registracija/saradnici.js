import {makeCard, drawCrop, jpegFromCanvas, photoExt, maxPhotoBytes, imageFromUrl} from './card.js?v=13';
// False in this draft. Do not set to true until the isolated acceptance checks pass.
const deploymentEnabled=false;
const base='https://qdhkdvjxsrljcnxmwpvj.supabase.co';
const key='sb_publishable_MvvoNjdb-GrQjdL7omBw0Q_sqU_9zcr';
const storeKey='trag24-newsroom-contributor-v1';
const get=id=>document.getElementById(id);
const form=get('compose'), list=get('list'), auth=get('auth');
const preview=makeCard({}, {canvas:true});
get('compose-preview').append(preview.card);
const cropControls=get('crop-controls'), cropZoom=get('crop-zoom'), cropX=get('crop-x'), cropY=get('crop-y');
let cropPhoto=null, cropLoad=null, cropEpoch=0;
const photoFeedback=text=>get('photo-feedback').textContent=text;
const cropState=()=>({zoom:Number(cropZoom.value),x:Number(cropX.value),y:Number(cropY.value)});
function resetCropControls(){cropZoom.value=100;cropX.value=50;cropY.value=50;get('crop-zoom-value').textContent='100%';}
function previewCopy(){preview.update({title:form.elements.title.value,category:form.elements.category.value,place:form.elements.place.value,source:form.elements.source.value});}
function repaint(){get('crop-zoom-value').textContent=cropZoom.value+'%';if(cropPhoto){drawCrop(preview.canvas,cropPhoto,cropState());preview.setCanvas();}}
function clearPhoto(pending=false){cropEpoch++;cropPhoto=null;cropLoad=null;cropControls.hidden=true;resetCropControls();preview.setPhoto(undefined,pending);photoFeedback('');}
get('crop-reset').onclick=()=>{resetCropControls();repaint();};
for(const c of [cropZoom,cropX,cropY])c.addEventListener('input',repaint);
form.addEventListener('input',previewCopy);
form.elements.image.addEventListener('change',()=>{
 const file=form.elements.image.files[0];clearPhoto(Boolean(edit?.photo_path));
 if(!file)return;
 if(!photoExt[file.type]||file.size>maxPhotoBytes){photoFeedback('Izaberi JPG, PNG ili WebP fotografiju do 6 MB.');return;}
 const current=cropEpoch;
 const url=URL.createObjectURL(file);
 photoFeedback('Učitavam fotografiju…');
 cropLoad=imageFromUrl(url).then(photo=>{
   if(current!==cropEpoch)return;
   cropPhoto=photo;cropControls.hidden=false;repaint();photoFeedback('');
 }).catch(err=>{if(current===cropEpoch){cropPhoto=null;photoFeedback(err.message);}})
 .finally(()=>URL.revokeObjectURL(url));
});
const fields=['author_name','title','body','category','place','source','contact'];
const formNames={author_name:'Ime autora',title:'Naslov',body:'Tekst vesti',category:'Rubrika',place:'Mesto događaja',source:'Izvor',contact:'Kontakt za redakciju'};
const composeFeedback=get('compose-feedback');
function composeNotice(message){composeFeedback.textContent=message;}
function fieldError(field,message){
 const input=form.elements[field];
 composeNotice(message);
 input.setAttribute('aria-invalid','true');
 input.focus();
}
function clearComposeErrors(){
 composeNotice('');
 for(const field of [...fields,'rights','image'])form.elements[field].removeAttribute('aria-invalid');
}
form.addEventListener('input',e=>e.target.removeAttribute('aria-invalid'));
const statuses={pending:'Čeka pregled',revision:'Vraćena na doradu',rejected:'Odbijena',approved:'Odobrena'};
let session=null, viewer=null, profile=null, edit=null, view='', epoch=0, refreshTask;
try{session=JSON.parse(sessionStorage.getItem(storeKey));}catch{}
const say=message=>get('message').textContent=message;
function node(tag,text){const element=document.createElement(tag);if(text)element.textContent=text;return element;}
function action(text,fn){const b=node('button',text);b.type='button';b.onclick=fn;return b;}
function save(data){session={access_token:data.access_token,refresh_token:data.refresh_token,expires_at:data.expires_at??Math.floor(Date.now()/1000)+data.expires_in};sessionStorage.setItem(storeKey,JSON.stringify(session));}
function clear(){session=null;viewer=null;profile=null;edit=null;view='';epoch++;sessionStorage.removeItem(storeKey);auth.hidden=false;get('work').hidden=true;get('profile').hidden=true;get('reset-password').hidden=true;list.replaceChildren();form.reset();get('password').reset();get('profile-form').reset();clearPhoto();previewCopy();}
const redirect=location.origin+location.pathname;
get('profile-form').elements.birth_year.max=String(new Date().getFullYear());
function checkedPassword(v){const pass=String(v);if(pass.length<12||new TextEncoder().encode(pass).length>72)throw new Error('Lozinka mora imati najmanje 12 znakova i najviše 72 bajta.');return pass;}
async function req(path,{data,body,method='GET',token=false,headers={},extra}={}){
 if(!deploymentEnabled)throw new Error('Registracija još nije otvorena.');
 if(token)await valid();
 const heads={apikey:key,...headers};
 if(token)heads.Authorization='Bearer '+session.access_token;
 if(data!==undefined){heads['Content-Type']='application/json';body=JSON.stringify(data);}
 const res=await fetch(base+path,{method,headers:heads,body,cache:'no-store',...extra});
 const result=await res.json().catch(()=>null);
 if(!res.ok){const failure=new Error(result?.msg??result?.message??result?.error??'Neuspešan zahtev.');failure.status=res.status;throw failure;}
 return result;
}
async function valid(){
 if(!session)throw new Error('Prijava je potrebna.');
 if(session.expires_at>Date.now()/1000+25)return;
 if(!refreshTask)refreshTask=req('/auth/v1/token?grant_type=refresh_token',{method:'POST',data:{refresh_token:session.refresh_token}}).then(save).finally(()=>{refreshTask=null;});
 await refreshTask;
}
function submit(id,fn){const f=get(id);f.addEventListener('submit',async e=>{e.preventDefault();const b=f.querySelector('button:not([type]),button[type=submit]');if(b.disabled)return;b.disabled=true;say('');try{await fn(new FormData(f));}catch(err){say(err.status===429?'Previše pokušaja. Sačekaj pa pokušaj ponovo.':err.message);}finally{b.disabled=false;}});}
submit('signup',async v=>{
 await req('/auth/v1/signup?redirect_to='+encodeURIComponent(redirect),{method:'POST',data:{email:String(v.get('email')).trim().toLowerCase(),password:checkedPassword(v.get('password'))}});
 get('signup').reset();say('Proveri mejl i potvrdi adresu. Ako već imaš nalog, prijavi se.');
});
submit('recover',async v=>{
 await req('/auth/v1/recover?redirect_to='+encodeURIComponent(redirect),{method:'POST',data:{email:String(v.get('email')).trim().toLowerCase()}});
 get('recover').reset();say('Ako nalog postoji, u mejlu ćeš dobiti link za promenu lozinke.');
});
submit('reset-form',async v=>{
 await req('/auth/v1/user',{method:'PUT',token:true,data:{password:checkedPassword(v.get('password'))}});
 get('reset-form').reset();get('reset-password').hidden=true;await init();
});
submit('profile-form',async v=>{
 const phone=String(v.get('phone')).trim();
 if(!/^\+?[0-9][0-9 ()-]{5,28}[0-9]$/.test(phone)||phone.replace(/\D/g,'').length<7||phone.replace(/\D/g,'').length>15)throw new Error('Unesi važeći broj telefona.');
 await req('/rest/v1/newsroom_contributor_profiles',{method:'POST',token:true,data:{full_name:String(v.get('full_name')).trim(),locality:String(v.get('locality')).trim(),phone,birth_year:Number(v.get('birth_year')),gender:v.get('gender')}});
 get('profile-form').reset();await init();
});
submit('password',async v=>{
 const data=await req('/auth/v1/token?grant_type=password',{method:'POST',data:{email:String(v.get('email')).trim(),password:v.get('password')}});
 get('password').reset(); save(data);await init();
});
get('logout').onclick=async()=>{try{await req('/auth/v1/logout?scope=local',{method:'POST',token:true});}catch{}finally{clear();say('Odjavljeni ste.');}};
function show(next){
 if(!viewer||!profile||!['compose','mine'].includes(next))return;
 view=next;const turn=++epoch;form.hidden=view!=='compose';list.hidden=view==='compose';
 document.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-current',String(b.dataset.view===view)));
 say('');if(!list.hidden)load(next,turn).catch(err=>{if(epoch===turn)say(err.message);});
}
function reset(){edit=null;form.reset();clearComposeErrors();get('compose-title').textContent='Pošalji vest';get('cancel').hidden=true;form.elements.contact.value=viewer?.email??'';form.elements.author_name.value=profile?.full_name??'';clearPhoto();previewCopy();}
document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>{if(b.dataset.view==='compose')reset();show(b.dataset.view);});
get('cancel').onclick=()=>{reset();show('mine');};
function objectPath(path){return path.split('/').map(encodeURIComponent).join('/');}
form.addEventListener('submit',async event=>{
 event.preventDefault();
 const button=form.querySelector('button[type=submit]');
 if(button.disabled||!viewer||!profile)return;
 clearComposeErrors();
 const values=Object.fromEntries(fields.map(n=>[n,form.elements[n].value.trim()]));
 for(const name of fields){
  const min=Math.max(1,form.elements[name].minLength||1);
  if(!values[name])return fieldError(name,'Popuni polje „'+formNames[name]+'“.');
  if(values[name].length<min)return fieldError(name,'Polje „'+formNames[name]+'“ mora da ima najmanje '+min+' znakova.');
 }
 const file=form.elements.image.files[0];
 if(file?.size&&!form.elements.rights.checked)return fieldError('rights','Označi da imaš pravo da dostaviš fotografiju.');
 if(file?.size&&(!photoExt[file.type]||file.size>maxPhotoBytes))return fieldError('image','Izaberi JPG, PNG ili WebP fotografiju do 6 MB.');
 const selectedEpoch=cropEpoch;
 const editId=edit?.id;
 button.disabled=true;
 button.textContent='Šaljem…';
 composeNotice('Šaljem vest redakciji…');
 let uploaded, stage='priprema';
 try{
  if(file?.size){
   await cropLoad;
   if(selectedEpoch!==cropEpoch||!cropPhoto)throw new Error('Fotografija nije spremna. Izaberi je ponovo.');
   repaint();
   const cropped=await jpegFromCanvas(preview.canvas);
   const path=viewer.id+'/'+crypto.randomUUID()+'.jpg';
   stage='fotografija';
   composeNotice('Šaljem fotografiju…');
   await req('/storage/v1/object/newsroom-photos/'+objectPath(path),{method:'POST',token:true,body:cropped,headers:{'Content-Type':'image/jpeg','x-upsert':'false'}});
   uploaded=path;
   values.photo_path=path;
  }
  stage='vest';
  composeNotice('Čuvam vest u redakciji…');
  if(editId)await req('/rest/v1/rpc/newsroom_resubmit',{method:'POST',token:true,data:{p_id:editId,...Object.fromEntries(Object.entries(values).map(([k,v])=>['p_'+k,v]))}});
  else await req('/rest/v1/newsroom_submissions',{method:'POST',token:true,data:values});
  reset();show('mine');say('Vest je sačuvana i čeka urednički pregled.');
 }catch(err){
  if(uploaded&&err.status>=400&&err.status<500)await req('/storage/v1/object/newsroom-photos/'+objectPath(uploaded),{method:'DELETE',token:true}).catch(()=>{});
  const detail=err.status===401?'Prijava je istekla. Pre nove prijave kopiraj tekst vesti.'
   :err.status===429?'Previše pokušaja. Sačekaj pa pokušaj ponovo.'
   :stage==='priprema'?err.message
   :stage==='vest'&&(!err.status||err.status>=500)?'Prijem nije potvrđen. Pre ponovnog slanja proveri da li se vest pojavila u „Moje prijave“.'
   :(stage==='fotografija'?'Slanje fotografije nije uspelo: ':'Vest nije sačuvana: ')+err.message;
  composeNotice(detail);composeFeedback.focus();
 }finally{
  button.disabled=false;
  button.textContent='Pošalji redakciji';
 }
});
async function load(next,turn){
 list.replaceChildren(node('h2','Moje prijave'),node('p','Učitavam…'));
 const where='&author_id=eq.'+encodeURIComponent(viewer.id);
 const records=await req('/rest/v1/newsroom_submissions?select=id,author_name,title,body,category,place,source,contact,photo_path,status,note,created_at&order=created_at.desc&limit=100'+where,{token:true});
 if(turn!==epoch)return;
 list.replaceChildren(node('h2','Moje prijave'));
 if(!records.length)list.append(node('p','Još nemaš poslatih vesti.'));
 for(const row of records){
  const card=node('article'), title=node('h2',row.title), marker=node('p',statuses[row.status]);marker.className='status-chip';
  const rendered=makeCard(row,{hasPhoto:Boolean(row.photo_path)});
  card.append(title,marker,node('p',[row.author_name,row.category,row.place].join(' · ')),rendered.card);
  const copy=node('p',row.body);copy.className='story-text';card.append(copy,node('p','Izvor: '+row.source));
  if(row.note)card.append(node('p','Napomena urednika: '+row.note));
  if(row.photo_path)card.append(action('Prikaži fotografiju',async e=>{
    const b=e.currentTarget;b.disabled=true;
    try{const {signedURL}=await req('/storage/v1/object/sign/newsroom-photos/'+objectPath(row.photo_path),{method:'POST',token:true,data:{expiresIn:60}});
    if(typeof signedURL!=='string'||!signedURL.startsWith('/object/sign/'))throw new Error('Fotografija nije dostupna.');
    rendered.setPhoto(base+'/storage/v1'+signedURL);b.remove();}catch(err){say(err.message);b.disabled=false;}
  }));
  if(row.status==='revision'){
   card.append(action('Doradi prijavu',()=>{reset();edit=row;for(const n of fields)form.elements[n].value=row[n];get('compose-title').textContent='Doradi prijavu';get('cancel').hidden=false;clearPhoto(Boolean(row.photo_path));previewCopy();show('compose');}));
  }
  list.append(card);
 }
}
async function init(){
 if(!session){auth.hidden=false;return;}
 try{
  viewer=await req('/auth/v1/user',{token:true});
  if(!viewer.email_confirmed_at){clear();say('Potvrdi imejl pre slanja vesti.');return;}
  const rows=await req('/rest/v1/newsroom_contributor_profiles?select=full_name&user_id=eq.'+encodeURIComponent(viewer.id)+'&limit=1',{token:true});
  profile=rows[0]??null;auth.hidden=true;get('profile').hidden=Boolean(profile);get('work').hidden=!profile;
  if(profile){reset();show('compose');}
 }catch(error){clear();say(error.status===401?'Prijava je istekla. Prijavi se ponovo.':'Otvaranje redakcije nije uspelo. Pokušaj ponovo.');}
}
const callback=new URLSearchParams(location.hash.slice(1));
if(!deploymentEnabled){
 session=null;sessionStorage.removeItem(storeKey);
 if(location.hash)history.replaceState(null,'',location.pathname+location.search);
 say('Registracija još nije otvorena.');
}else{
if(callback.has('access_token')||callback.has('error')){
 history.replaceState(null,'',location.pathname+location.search);
 if(callback.has('access_token')&&callback.has('refresh_token')){
  save({access_token:callback.get('access_token'),refresh_token:callback.get('refresh_token'),expires_at:Number(callback.get('expires_at'))||Math.floor(Date.now()/1000)+Number(callback.get('expires_in')||3600)});
 } else say('Prijavni link je istekao ili nije važeći. Zatraži novi.');
}
if(callback.get('type')==='recovery'&&session){auth.hidden=true;get('reset-password').hidden=false;}else init();

}
