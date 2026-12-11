(() => {
  const root = 'https://qdhkdvjxsrljcnxmwpvj.supabase.co';
  const apikey = 'sb_publishable_MvvoNjdb-GrQjdL7omBw0Q_sqU_9zcr';
  const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
  const categories = Object.freeze({Politika:'Politika',Hronika:'Hronika','Društvo':'Društvo',Sport:'Sport',Ekonomija:'Ekonomija',Zabava:'Zabava',Vreme:'Vreme',Vremenska:'Vreme'});
  const publicationId = row => 'redakcija-' + row.id;
  const photoUrl = id => root+'/functions/v1/trag24-public-photo?id='+encodeURIComponent(id);
  function normalize(rows) {
    const seen = new Set();
    return (Array.isArray(rows) ? rows : []).filter(row => {
      if (!row || typeof row.id !== 'string' || !uuid.test(row.id) || seen.has(row.id) ||
        typeof row.title !== 'string' || !row.title.trim() ||
        typeof row.body !== 'string' || !row.body.trim() ||
        typeof row.published_at !== 'string' || !Number.isFinite(Date.parse(row.published_at))) return false;
      seen.add(row.id);
      return true;
    }).map(row => ({
      id:publicationId(row), title:row.title, body:row.body, published_at:row.published_at,
      category:Object.hasOwn(categories,row.category) ? categories[row.category] : 'Društvo',
      region:row.category==='Svet'?'Svet':'Srbija', photo:row.has_photo===true?photoUrl(row.id):null
    }));
  }
  async function fetchPublic() {
    const controller = new AbortController();
    const deadline = setTimeout(() => controller.abort(), 2600);
    try {
      const res = await fetch(root+'/rest/v1/rpc/trag24_public_newsroom', {
        method:'POST', headers:{apikey,'Content-Type':'application/json'}, body:'{}',
        signal:controller.signal, cache:'no-store'
      });
      return res.ok ? normalize(await res.json()) : [];
    } catch { return []; } finally { clearTimeout(deadline); }
  }
  function news(row) {
    const summary=row.body.replace(/\s+/g,' ').trim();
    return { id:row.id, title:row.title, summary:summary.length>360?summary.slice(0,357)+'…':summary,
      category:row.category, region:row.region, published_at:row.published_at, source:'TRAG 24 Redakcija',
      source_url:new URL('./analize.html#'+row.id,location.href).href, newsroom:true, newsroom_photo:row.photo };
  }
  function analysis(row) {
    return { id:row.id, naslov:row.title, kategorija:row.category, region:row.region,
      objavljeno_u:row.published_at, tekst:row.body.split(/\n+/).filter(Boolean), status:'objavljeno',
      autor:'TRAG 24 Redakcija', newsroom:true, newsroom_photo:row.photo };
  }
  window.trag24Redakcija = {fetchPublic, news, analysis};
})();
