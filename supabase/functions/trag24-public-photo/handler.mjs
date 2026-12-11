const uuid = '[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}';
const idPattern = new RegExp('^'+uuid+'$', 'i');
const pathPattern = new RegExp('^'+uuid+'/'+uuid+'\\.(jpg|png|webp)$', 'i');
const allowedTypes = Object.freeze({jpg:'image/jpeg',png:'image/png',webp:'image/webp'});
const missing = () => new Response('Not found',{status:404,headers:{'Cache-Control':'no-store'}});
const unavailable = () => new Response('Unavailable',{status:503,headers:{'Cache-Control':'no-store'}});
export function makeHandler({base, serviceKey, request=fetch}) {
  const headers = {apikey:serviceKey, Authorization:'Bearer '+serviceKey};
  return async req => {
    if (req.method !== 'GET') return new Response(null,{status:405,headers:{Allow:'GET'}});
    const params = new URL(req.url).searchParams;
    const id = params.get('id');
    if (!id || !idPattern.test(id) || params.getAll('id').length!==1) return missing();
    if (!base || !serviceKey) return unavailable();
    try {
      const result = await request(base+'/rest/v1/rpc/trag24_published_photo_path',{
        method:'POST',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify({p_id:id})
      });
      if (!result.ok) return unavailable();
      const path = await result.json();
      const extension = typeof path==='string' ? path.match(pathPattern)?.[1].toLowerCase() : null;
      if (!extension) return missing();
      const mediaType = allowedTypes[extension];
      const photo = await request(base+'/storage/v1/object/authenticated/newsroom-photos/'+path,{headers});
      if (photo.status===404) return missing();
      if (!photo.ok || photo.headers.get('content-type')?.split(';')[0].trim().toLowerCase()!==mediaType || !photo.body) return unavailable();
      return new Response(photo.body,{headers:{'Content-Type':mediaType,'Cache-Control':'public, max-age=60','X-Content-Type-Options':'nosniff'}});
    } catch { return unavailable(); }
  };
}
