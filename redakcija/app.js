import { projectUrl, publishableKey } from './config.js';

const get = id => document.getElementById(id);
const content = get('content');
const form = get('submission');
const page = new URL(location.href);
const articleId = page.searchParams.get('vest');
const editorMode = page.searchParams.has('panel');
const messages = { pending: 'Čeka pregled', revision: 'Vraćena na doradu', rejected: 'Odbijena', published: 'Objavljena' };
const fields = ['author', 'title', 'body', 'category', 'region', 'place', 'source', 'contact'];
const metadata = 'id,author,title,body,category,region,place,source,contact,status,note,version';
let database;
let editing;
let submissionId;

function element(tag, value) {
  const node = document.createElement(tag);
  if (value != null) node.textContent = value;
  return node;
}

function announce(message) {
  get('status').textContent = message;
}

async function run(container, action) {
  const controls = [...container.querySelectorAll('button:not(:disabled)')];
  controls.forEach(button => { button.disabled = true; });
  try {
    await action();
  } catch (error) {
    announce(error.message || 'Došlo je do greške. Pokušajte ponovo.');
  } finally {
    controls.forEach(button => { button.disabled = false; });
  }
}

function unwrap({data, error}) {
  if (error) throw error;
  return data;
}

function button(label, action) {
  const node = element('button', label);
  node.type = 'button';
  node.addEventListener('click', () => run(node.parentElement, action));
  return node;
}

function article(row) {
  const card = element('article');
  const body = element('p', row.body);
  body.className = 'story-text';
  card.append(element('h2', row.title), element('p', [row.category, row.place, row.author].join(' · ')));
  if (row.photo) {
    const photo = element('img');
    photo.alt = 'Fotografija uz vest';
    photo.src = row.photo;
    card.append(photo);
  }
  card.append(body, element('p', 'Izvor — ' + row.source));
  return card;
}

function resetForm() {
  form.reset();
  form.elements.image.required = true;
  get('cancel').hidden = true;
  editing = null;
  submissionId = crypto.randomUUID();
}

async function photoData(file) {
  if (!['image/jpeg','image/png','image/webp'].includes(file.type) || file.size > 12_000_000) {
    throw Error('Izaberite JPG, PNG ili WebP fotografiju do 12 MB.');
  }
  const bitmap = await createImageBitmap(file);
  try {
    const canvas = element('canvas');
    for (const size of [1200, 900, 640]) {
      const ratio = Math.min(1, size / Math.max(bitmap.width, bitmap.height));
      canvas.width = Math.max(1, Math.round(bitmap.width * ratio));
      canvas.height = Math.max(1, Math.round(bitmap.height * ratio));
      canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      const photo = canvas.toDataURL('image/jpeg', 0.8);
      if (photo.length <= 550000) return photo;
    }
    throw Error('Fotografija je prevelika.');
  } finally {
    bitmap.close();
  }
}

async function renderSubmissions(user) {
  const rows = unwrap(await database.from('trag24_submissions').select(metadata)
    .eq('author_id', user.id).order('created_at', {ascending:false}));
  content.replaceChildren(element('h2','Moje prijave'));
  if (!rows.length) content.append(element('p','Još nema prijava.'));
  for (const row of rows) {
    const card = element('article');
    card.append(element('h3',row.title), element('p',messages[row.status]));
    if (row.note) card.append(element('p', row.note));
    if (row.status === 'revision') card.append(button('Doradi prijavu', () => {
      editing = row;
      for (const field of fields) form.elements[field].value = row[field];
      form.elements.image.value = '';
      form.elements.image.required = false;
      get('cancel').hidden = false;
      form.scrollIntoView();
      form.elements.title.focus();
    }));
    if (row.status === 'published') {
      const link = element('a','Otvori vest');
      link.href = '?vest=' + encodeURIComponent(row.id);
      card.append(link);
    }
    content.append(card);
  }
}

async function renderEditor() {
  const rows = unwrap(await database.from('trag24_submissions').select(metadata)
    .eq('status','pending').order('created_at'));
  const rankings = element('section');
  const month = element('input');
  month.type = 'month';
  month.value = new Intl.DateTimeFormat('sv-SE',{year:'numeric',month:'2-digit',timeZone:'Europe/Belgrade'}).format();
  const currentMonth = month.value;
  const label = element('label','Mesec');
  label.append(month);
  const results = element('div');
  const loadRankings = async () => {
    if (!month.value) return;
    const selectedMonth = month.value;
    const monthStart = selectedMonth + '-01';
    const [scores, winner] = (await Promise.all([
      database.rpc('trag24_monthly',{month_start:monthStart}),
      database.from('trag24_winners').select('author_id').eq('month_start',monthStart).maybeSingle()
    ])).map(unwrap);
    if (month.value !== selectedMonth) return;
    results.replaceChildren();
    if (!scores.length) return results.append(element('p','Nema objavljenih vesti za ovaj mesec.'));
    const leaders = scores.filter(score => score.published_count === scores[0].published_count);
    results.append(element('p', leaders.length > 1 ? 'Prvo mesto je izjednačeno. Urednik bira pobednika.' : 'Vodeći autor — ' + leaders[0].author));
    const list = element('ol');
    for (const score of scores) list.append(element('li', score.author + ' · ' + score.published_count + ' objava · ' + score.contact));
    results.append(list);
    if (winner) {
      const author = scores.find(score => score.author_id === winner.author_id);
      results.append(element('p','Izabrani novinar meseca — ' + (author?.author || 'evidentiran')));
    } else if (selectedMonth < currentMonth) {
      for (const leader of leaders) {
        results.append(button('Izaberi — ' + leader.author, async () => {
          if (!confirm('Evidentirati izbor za ' + selectedMonth + '?')) return;
          unwrap(await database.rpc('trag24_choose_winner',{
            selected_month:monthStart, selected_author:leader.author_id
          }));
          await loadRankings();
        }));
      }
    }
  };
  month.addEventListener('change', () => run(rankings, loadRankings));
  rankings.append(element('h2','Novinar meseca'),label,results);
  content.replaceChildren(rankings, element('h2','Prijave za pregled'));
  if (!rows.length) content.append(element('p','Nema prijava za pregled.'));
  for (const row of rows) {
    const card = article(row);
    card.append(element('p','Kontakt redakciji — ' + row.contact));
    const photo = button('Prikaži fotografiju', async () => {
      const result = unwrap(await database.from('trag24_submissions').select('photo').eq('id',row.id).single());
      const img = element('img');
      img.alt = 'Fotografija iz prijave';
      img.src = result.photo;
      photo.replaceWith(img);
    });
    const feedback = element('textarea');
    feedback.maxLength = 2000;
    const note = element('label','Napomena autoru');
    note.append(feedback);
    card.append(photo,note);
    for (const [decision, label] of Object.entries({published:'Odobri i objavi',revision:'Vrati na doradu',rejected:'Odbij'})) {
      card.append(button(label, async () => {
        if (decision === 'published' && !confirm('Objaviti ovu vest na TRAG 24?')) return;
        unwrap(await database.rpc('trag24_review', {
          news_id:row.id, expected_version:row.version, decision, feedback:feedback.value.trim()
        }));
        announce(messages[decision] + '.');
        await renderEditor();
      }));
    }
    content.append(card);
  }
  await loadRankings();
}

async function start() {
  if (!projectUrl || !publishableKey) return announce('Rubrika još nije otvorena za prijave.');
  const {createClient} = await import('https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.49.4/+esm');
  database = createClient(projectUrl,publishableKey);
  if (articleId) {
    get('heading').textContent = 'Vest čitaoca';
    const rows = unwrap(await database.rpc('trag24_public_news',{news_id:articleId}));
    if (!rows.length) return announce('Vest nije dostupna.');
    document.title = rows[0].title + ' | TRAG 24';
    content.append(article(rows[0]));
    return;
  }
  if (editorMode) get('heading').textContent = 'Urednički panel';
  const {session} = unwrap(await database.auth.getSession());
  if (!session) {
    get('signin').hidden = false;
    const login = get('login');
    login.addEventListener('submit', event => {
      event.preventDefault();
      run(login, async () => {
        unwrap(await database.auth.signInWithOtp({
          email:login.elements.email.value.trim(),
          options:{emailRedirectTo:page.origin + page.pathname + page.search, shouldCreateUser:!editorMode}
        }));
        announce('Proverite imejl za link za prijavu.');
      });
    });
    return;
  }
  get('account').hidden = false;
  get('signout').onclick = () => run(get('account'), async () => {
    unwrap(await database.auth.signOut());
    location.reload();
  });
  const editors = unwrap(await database.from('trag24_editors').select('user_id'));
  if (editorMode) {
    if (!editors.length) return announce('Ovaj nalog nema urednički pristup.');
    return renderEditor();
  }
  get('editor-link').hidden = !editors.length;
  get('editor-link').onclick = () => { location.search = '?panel'; };
  resetForm();
  form.hidden = false;
  get('cancel').onclick = resetForm;
  form.addEventListener('submit', event => {
    event.preventDefault();
    run(form, async () => {
      const data = Object.fromEntries(fields.map(field => [field,form.elements[field].value.trim()]));
      const file = form.elements.image.files[0];
      if (file) data.photo = await photoData(file);
      if (editing) unwrap(await database.rpc('trag24_revise', {
        news_id:editing.id, expected_version:editing.version, changes:data
      }));
      else unwrap(await database.from('trag24_submissions').insert({id:submissionId,...data}));
      resetForm();
      announce('Vest je poslata redakciji.');
      await renderSubmissions(session.user);
    });
  });
  await renderSubmissions(session.user);
}

start().catch(error => announce(error.message || 'Rubrika trenutno nije dostupna.'));
