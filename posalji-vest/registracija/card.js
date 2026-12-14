// One TRAG 24 card for author and editor; the exact crop is stored as the image.
export const photoExt={'image/jpeg':'jpg','image/png':'png','image/webp':'webp'};
export const maxPhotoBytes=6000000;
export const photoWidth=1080, photoHeight=626;
export function cropGeometry(width,height,zoom=100,x=50,y=50,outWidth=photoWidth,outHeight=photoHeight){
 const scale=Math.max(outWidth/width,outHeight/height)*zoom/100;
 const w=width*scale,h=height*scale;
 return {left:(outWidth-w)*x/100 || 0,top:(outHeight-h)*y/100 || 0,width:w,height:h};
}
export function drawCrop(canvas,img,{zoom=100,x=50,y=50}={}){
 const {width,height}=canvas;
 const box=cropGeometry(img.naturalWidth,img.naturalHeight,zoom,x,y,width,height);
 const c=canvas.getContext('2d',{alpha:false});
 c.fillStyle='#102440';c.fillRect(0,0,width,height);
 c.imageSmoothingQuality='high';c.drawImage(img,box.left,box.top,box.width,box.height);
}
function html(tag,text,cls){
 const e=document.createElement(tag);
 if(text)e.textContent=text;
 if(cls)e.className=cls;
 return e;
}
export function makeCard(values={}, {photo=undefined,canvas=false,hasPhoto=false}={}){
 const card=html('div',null,'regular-card'),face=html('div',null,'regular-face');
 const media=html('div',null,'regular-media'),label=html('span',null,'regular-credit');
 const img=html('img',null,'draft-photo');img.alt='';img.decoding='async';
 const picture=canvas?html('canvas'):null;
 if(picture){picture.width=photoWidth;picture.height=photoHeight;picture.hidden=true;media.append(picture);}
 media.append(img,label);
 const brand=html('span','TRAG ','regular-logo');brand.append(html('b','24'));
 const copy=html('div',null,'regular-copy'),meta=html('div',null,'regular-meta');
 const category=html('span',null,'regular-label'),place=html('span',null,'regular-caption'),title=html('p',null,'regular-title'),sourceLine=html('div',null,'regular-source');
 meta.append(category,place);copy.append(meta,title);media.append(brand);face.append(media,copy);card.append(face,sourceLine);
 const update=(v)=>{category.textContent=v.category?.trim()||'Rubrika';place.textContent=v.place?.trim()||'Mesto događaja';title.textContent=v.title?.trim()||'Naslov vesti';sourceLine.textContent='Izvor: '+(v.source?.trim()||'nije unet');};
 const setPhoto=(source, pending=false)=>{if(picture)picture.hidden=true;img.hidden=pending;img.src=source||'../ogledna-fotografija.webp';label.hidden=Boolean(source);label.textContent=pending?'Fotografija uz prijavu':'AI ilustracija';label.className=pending?'photo-pending':'regular-credit';};
 const setCanvas=()=>{if(!picture)return;picture.hidden=false;img.hidden=true;label.hidden=true;};
 update(values);setPhoto(photo,hasPhoto&&!photo);
 return {card,canvas:picture,update,setPhoto,setCanvas};
}
export function imageFromUrl(url){
 return new Promise((resolve,reject)=>{const image=new Image();image.onload=()=>resolve(image);image.onerror=()=>reject(new Error('Slika ne može da se otvori. Izaberi drugu fotografiju.'));image.src=url;});
}
export function jpegFromCanvas(canvas){
 return new Promise((resolve,reject)=>{canvas.toBlob(blob=>blob?resolve(blob):reject(new Error('Kadar nije mogao da se sačuva. Pokušaj ponovo.')),'image/jpeg',.91);});
}
