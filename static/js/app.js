let allPosts = [];
let activeFilter = 'all';
let selectedReferenceFilename = null;
let activeLogoName = 'eikairon_sample.png';

const TAB_TITLES = {
  'studio': 'Stüdyo',
  'gallery-tab': 'Galeri & Kuyruk',
  'calendar-tab': 'Takvim & Bağlantılar',
  'flows-tab': 'Akışlar & Kuyruk',
  'brand-tab': 'Brand Kit'
};

function switchTab(tabId, btn) {
  document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
  document.getElementById(tabId).classList.add('active');
  if (btn) btn.classList.add('active');
  document.getElementById('topbar-title').innerText = TAB_TITLES[tabId] || 'Eikairon';
}

function showToast(msg) {
  const container = document.getElementById('toast-container');
  const el = document.createElement('div');
  el.className = 'toast';
  el.innerText = msg;
  container.appendChild(el);
  setTimeout(() => el.remove(), 3500);
}

function goStudioStep(step) {
  document.querySelectorAll('.studio-step').forEach(s => s.classList.remove('active'));
  document.querySelectorAll('.wiz-pill').forEach(b => b.classList.remove('active'));
  const target = document.getElementById(`studio-step-${step}`);
  if (target) target.classList.add('active');
  const pill = document.querySelector(`.wiz-pill[data-step="${step}"]`);
  if (pill) pill.classList.add('active');
}

function selectRatio(ratio, btn) {
  document.getElementById('aspect_ratio').value = ratio;
  document.querySelectorAll('.ratio-pill').forEach(p => p.classList.remove('active'));
  btn.classList.add('active');
}

async function checkStatus() {
  try {
    const res = await fetch('/api/status');
    if (!res.ok) return;
    const s = await res.json();
    document.getElementById('dot-comfy').className = `dot ${s.comfyui ? 'online' : 'offline'}`;
    document.getElementById('lbl-comfy').innerText = s.comfyui ? 'Hazır' : 'Kapalı';
    document.getElementById('dot-ollama').className = `dot ${s.ollama ? 'online' : 'offline'}`;
    document.getElementById('lbl-ollama').innerText = s.ollama ? 'Aktif' : 'Kapalı';
  } catch { /* ignore */ }
}

function filterGallery(status, btn) {
  activeFilter = status;
  document.querySelectorAll('.filter-pill').forEach(p => p.classList.remove('active'));
  if (btn) btn.classList.add('active');
  renderGallery();
}

function renderGallery() {
  const el = document.getElementById('gallery');
  const filtered = activeFilter === 'all' ? allPosts : allPosts.filter(p => p.status === activeFilter);
  if (!filtered.length) {
    el.innerHTML = '<div style="color:var(--text-dim); font-size:13px;">Bu filtrede henüz kare yok.</div>';
    return;
  }
  el.innerHTML = filtered.map(p => {
    const name = p.image_path.split(/[\\/]/).pop();
    const plat = p.platform || 'instagram';
    const approveBtn = p.status === 'draft'
      ? `<button class="btn btn-ok" onclick="approvePost(${p.id})">Kuyruğa Al</button>` : '';
    return `<div class="post-card">
      <img class="post-thumb" src="/outputs/${name}" onclick="openLightbox(${p.id})" alt="${p.topic || 'Kare'}" />
      <div class="post-body">
        <div style="display:flex; gap:6px; align-items:center;">
          <span class="badge ${p.status}">${p.status}</span>
          <span class="badge" style="background:rgba(99,102,241,0.12); color:var(--ai-indigo);">${plat}</span>
        </div>
        <div style="font-size:12px; color:var(--text-muted); overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">${p.prompt}</div>
        <div style="display:flex; gap:6px; margin-top:auto; flex-wrap:wrap; align-items:center;">
          ${approveBtn}
          <select id="pub-sel-${p.id}" style="width:auto; padding:5px 8px; font-size:12px;">
            <option value="instagram" ${plat === 'instagram' ? 'selected' : ''}>Instagram</option>
            <option value="facebook" ${plat === 'facebook' ? 'selected' : ''}>Facebook</option>
            <option value="linkedin" ${plat === 'linkedin' ? 'selected' : ''}>LinkedIn</option>
          </select>
          <button class="btn btn-secure" style="padding:6px 10px; font-size:12px;" onclick="publishPost(${p.id}, document.getElementById('pub-sel-${p.id}').value)">Yayınla</button>
          <button class="btn" style="padding:6px 10px; font-size:12px;" onclick="useAsReference('${name}')">Referans Al</button>
          <button class="btn btn-del" onclick="deletePost(${p.id})">Sil</button>
        </div>
      </div>
    </div>`;
  }).join('');
}

async function loadPosts() {
  const res = await fetch('/api/posts');
  allPosts = await res.json();
  renderGallery();
  loadFlows();
}

async function loadFlows() {
  const res = await fetch('/api/flows');
  if (!res.ok) return;
  const flows = await res.json();
  const grid = document.getElementById('flows-grid');
  if (!grid) return;

  grid.innerHTML = flows.map(f => {
    const prefix = f.platform === 'instagram' ? '' : (f.platform === 'facebook' ? 'fb_' : `${f.platform}_`);
    const thumbs = (f.queued_items || []).map(item => {
      const fname = item.image_path.split(/[\\/]/).pop();
      return `<img src="/outputs/${fname}" title="${item.topic || ''}" style="width:48px; height:48px; object-fit:cover; border-radius:6px; border:1px solid var(--border);" />`;
    }).join('');
    const canEdit = f.platform !== 'youtube';

    return `<div class="card">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
        <h3 class="card-title" style="margin:0;">${f.label}</h3>
        <span class="badge ${f.connected ? 'queued' : 'draft'}">${f.connected ? 'Bağlı' : 'Token Yok'}</span>
      </div>
      <div style="display:flex; gap:12px; font-size:12px; color:var(--text-muted); margin-bottom:12px;">
        <span>Taslak: <b>${f.draft_count}</b></span>
        <span>Kuyruk: <b>${f.queued_count}</b></span>
        <span>Yayında: <b>${f.published_count}</b></span>
      </div>
      ${thumbs ? `<div style="display:flex; gap:6px; margin-bottom:12px;">${thumbs}</div>` : '<div style="font-size:12px; color:var(--text-dim); margin-bottom:12px;">Kuyrukta bekleyen kare yok.</div>'}
      ${canEdit ? `
      <div class="field-group">
        <label class="field-label">Saatler / Günler</label>
        <input id="flow-times-${f.platform}" value="${f.schedule_times || ''}" placeholder="09:00,18:00 veya MON,WED@09:00" />
      </div>
      <div class="field-group">
        <label class="field-label">Otomatik Konu</label>
        <input id="flow-topic-${f.platform}" value="${f.auto_topic || ''}" placeholder="Platforma özel konu" />
      </div>
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <label style="display:flex; align-items:center; gap:6px; font-size:13px;">
          <input id="flow-en-${f.platform}" type="checkbox" ${f.auto_enabled ? 'checked' : ''} /> Otomatik Aktif
        </label>
        <button class="btn btn-secure" onclick="saveFlow('${f.platform}', '${prefix}')">Akışı Kaydet</button>
      </div>` : '<div style="font-size:12px; color:var(--text-dim);">YouTube Shorts/Video akışı yakında aktif olacak.</div>'}
    </div>`;
  }).join('');
}

async function saveFlow(platform, prefix) {
  const payload = {};
  payload[`${prefix}schedule_times`] = document.getElementById(`flow-times-${platform}`).value;
  payload[`${prefix}auto_topic`] = document.getElementById(`flow-topic-${platform}`).value;
  payload[`${prefix}auto_enabled`] = document.getElementById(`flow-en-${platform}`).checked ? 'true' : 'false';
  await fetch('/api/settings', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  showToast(`${platform} akışı kaydedildi.`);
  loadFlows();
}

function openLightbox(id) {
  const post = allPosts.find(p => p.id === id);
  if (!post) return;
  const name = post.image_path.split(/[\\/]/).pop();
  document.getElementById('lb-img').src = `/outputs/${name}`;
  document.getElementById('lb-status').className = `badge ${post.status}`;
  document.getElementById('lb-status').innerText = post.status;
  document.getElementById('lb-prompt').innerText = post.prompt;
  document.getElementById('lb-caption').innerText = post.caption;
  document.getElementById('lightbox').classList.add('open');
}

function closeLightbox() {
  document.getElementById('lightbox').classList.remove('open');
}

async function approvePost(id) {
  await fetch(`/api/posts/${id}/approve`, { method: 'POST' });
  showToast('Kare kuyruğa alındı.');
  loadPosts();
}

async function publishPost(id, platform) {
  const res = await fetch(`/api/posts/${id}/publish`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ platform })
  });
  const data = await res.json();
  if (!res.ok) {
    showToast(data.detail || 'Yayın başarısız.');
    return;
  }
  showToast(`${platform} üzerinde yayınlandı!`);
  loadPosts();
}

async function deletePost(id) {
  await fetch(`/api/posts/${id}`, { method: 'DELETE' });
  showToast('Kare silindi.');
  loadPosts();
}

function copyText(elementId) {
  const text = document.getElementById(elementId).innerText;
  navigator.clipboard.writeText(text).then(() => showToast('Panoya kopyalandı.'));
}

function renderWeekStrip() {
  const raw = document.getElementById('schedule_times').value || '';
  const days = ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN'];
  const labels = { MON: 'Pzt', TUE: 'Sal', WED: 'Çar', THU: 'Per', FRI: 'Cum', SAT: 'Cmt', SUN: 'Paz' };
  const map = {};
  days.forEach(d => map[d] = []);

  raw.split(';').forEach(block => {
    const clean = block.trim();
    if (!clean) return;
    let targetDays = days;
    let times = clean;
    if (clean.includes('@')) {
      const [dPart, tPart] = clean.split('@', 2);
      targetDays = dPart.split(',').map(x => x.trim().toUpperCase()).filter(Boolean);
      times = tPart;
    }
    times.split(',').map(t => t.trim()).filter(t => t.includes(':')).forEach(t => {
      targetDays.forEach(d => { if (map[d]) map[d].push(t); });
    });
  });

  document.getElementById('week-strip').innerHTML = days.map(d => {
    const active = map[d].length > 0;
    return `<div class="day-cell ${active ? 'active' : ''}">
      <div class="day-name">${labels[d]}</div>
      <div class="day-times">${active ? map[d].join(', ') : '—'}</div>
    </div>`;
  }).join('');
}

function updateBrandPreview() {
  const pos = document.getElementById('brand_logo_position').value;
  const titleColor = document.getElementById('brand_title_color').value;
  const barColor = document.getElementById('brand_bar_color').value;
  const opacity = parseFloat(document.getElementById('brand_logo_opacity').value || '0.85');
  const logo = document.getElementById('bp-logo');
  const bar = document.getElementById('bp-bar');

  bar.style.color = titleColor;
  bar.style.background = `${barColor}cc`;

  logo.innerHTML = `<img src="/logos/${activeLogoName}" style="height:26px; display:block; opacity:${opacity};" />`;
  logo.style.top = pos.startsWith('top') ? '12px' : 'auto';
  logo.style.bottom = pos.startsWith('bottom') ? '60px' : 'auto';
  logo.style.left = pos.endsWith('left') ? '12px' : 'auto';
  logo.style.right = pos.endsWith('right') ? '12px' : 'auto';
}

function useAsReference(filename) {
  selectedReferenceFilename = filename;
  document.getElementById('ref-active-label').innerText = `Referans: ${filename}`;
  document.getElementById('ref-active-bar').style.display = 'flex';
  const ctrl = document.getElementById('control_type');
  if (ctrl.value === 'none') ctrl.value = 'img2img';
  const studioBtn = document.querySelector('.nav-btn[data-tab="studio"]');
  switchTab('studio', studioBtn);
  showToast('Kare sonraki üretim için referans olarak seçildi.');
}

function clearReference() {
  selectedReferenceFilename = null;
  document.getElementById('ref-active-bar').style.display = 'none';
  document.getElementById('reference_image').value = '';
}

async function loadLogos() {
  const res = await fetch('/api/brand/logos');
  if (!res.ok) return;
  const data = await res.json();
  activeLogoName = data.active_logo || 'eikairon_sample.png';
  const sel = document.getElementById('quick-logo-select');
  sel.innerHTML = data.logos.map(name =>
    `<option value="${name}" ${name === activeLogoName ? 'selected' : ''}>${name}</option>`
  ).join('');
  updateBrandPreview();
}

async function selectActiveLogo(name) {
  activeLogoName = name;
  await fetch('/api/settings', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ active_logo: name })
  });
  updateBrandPreview();
  showToast(`Aktif filigran: ${name}`);
}

async function uploadLogo() {
  const input = document.getElementById('logo-upload-input');
  if (!input.files || !input.files.length) {
    showToast('Lütfen bir PNG/WebP/JPG dosya seçin.');
    return;
  }
  const fd = new FormData();
  fd.append('file', input.files[0]);
  const res = await fetch('/api/brand/logo', { method: 'POST', body: fd });
  if (res.ok) {
    input.value = '';
    await loadLogos();
    showToast('Logo yüklendi ve aktif edildi.');
  }
}

async function deleteActiveLogo() {
  await fetch(`/api/brand/logo/${encodeURIComponent(activeLogoName)}`, { method: 'DELETE' });
  await loadLogos();
  showToast('Logo kaldırıldı.');
}

async function loadSettings() {
  const res = await fetch('/api/settings');
  const s = await res.json();
  document.getElementById('schedule_times').value = s.schedule_times || '';
  document.getElementById('timezone').value = s.timezone || 'Europe/Istanbul';
  document.getElementById('auto_topic').value = s.auto_topic || '';
  document.getElementById('ig_user_id').value = s.ig_user_id || '';
  document.getElementById('fb_page_id').value = s.fb_page_id || '';
  document.getElementById('linkedin_author_urn').value = s.linkedin_author_urn || '';
  document.getElementById('ig_access_token').value = '';
  document.getElementById('ig_access_token').placeholder = s.ig_token_set === 'true'
    ? 'Instagram Access Token (Kayıtlı - Şifreli)'
    : 'Instagram Access Token';

  const igBadge = document.getElementById('ig-token-badge');
  igBadge.className = `badge ${s.ig_token_set === 'true' ? 'queued' : 'draft'}`;
  igBadge.innerText = s.ig_token_set === 'true' ? 'Kayıtlı' : 'Tanımlı Değil';

  const oaiBadge = document.getElementById('openai-key-badge');
  oaiBadge.className = `badge ${s.openai_key_set === 'true' ? 'queued' : 'draft'}`;
  oaiBadge.innerText = s.openai_key_set === 'true' ? 'Kayıtlı' : 'Yok';

  const antBadge = document.getElementById('anthropic-key-badge');
  antBadge.className = `badge ${s.anthropic_key_set === 'true' ? 'queued' : 'draft'}`;
  antBadge.innerText = s.anthropic_key_set === 'true' ? 'Kayıtlı' : 'Yok';

  const fbBadge = document.getElementById('fb-token-badge');
  fbBadge.className = `badge ${s.fb_token_set === 'true' ? 'queued' : 'draft'}`;
  fbBadge.innerText = s.fb_token_set === 'true' ? 'Kayıtlı' : 'Yok';

  const liBadge = document.getElementById('linkedin-token-badge');
  liBadge.className = `badge ${s.linkedin_token_set === 'true' ? 'queued' : 'draft'}`;
  liBadge.innerText = s.linkedin_token_set === 'true' ? 'Kayıtlı' : 'Yok';

  const ytBadge = document.getElementById('youtube-token-badge');
  ytBadge.className = `badge ${s.youtube_token_set === 'true' ? 'queued' : 'draft'}`;
  ytBadge.innerText = s.youtube_token_set === 'true' ? 'Kayıtlı' : 'Yok';

  document.getElementById('auto_enabled').checked = s.auto_enabled === 'true';
  document.getElementById('brand_font').value = s.brand_font || 'C:/Windows/Fonts/segoeui.ttf';
  document.getElementById('brand_logo_position').value = s.brand_logo_position || 'top-right';
  document.getElementById('brand_logo_scale').value = s.brand_logo_scale || '0.16';
  document.getElementById('brand_logo_opacity').value = s.brand_logo_opacity || '0.85';
  document.getElementById('brand_watermark_text').value = s.brand_watermark_text || '';
  document.getElementById('brand_title_color').value = s.brand_title_color || '#f8fafc';
  document.getElementById('brand_bar_color').value = s.brand_bar_color || '#0f172a';
  if (s.active_logo) activeLogoName = s.active_logo;
  renderWeekStrip();
  updateBrandPreview();
}

function readFileAsBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

function _setPipelineStep(activeId, doneIds) {
  ['step-ai', 'step-gpu', 'step-post', 'step-done'].forEach(id => {
    const el = document.getElementById(id);
    if (!el) return;
    el.className = 'p-step';
    if (doneIds.includes(id)) el.classList.add('done');
    else if (id === activeId) el.classList.add('active');
  });
}

function startProgressStream() {
  const wrap = document.getElementById('progress-wrap');
  const fill = document.getElementById('progress-fill');
  const txt = document.getElementById('progress-text');
  wrap.style.display = 'flex';
  fill.style.width = '5%';
  _setPipelineStep('step-ai', []);
  txt.innerText = '%0 — Prompt AI & Model hazırlanıyor...';

  const es = new EventSource('/api/progress');
  es.onmessage = (ev) => {
    try {
      const p = JSON.parse(ev.data);
      fill.style.width = `${Math.max(5, p.percent || 0)}%`;
      if (p.stage === 'sampling') {
        _setPipelineStep('step-gpu', ['step-ai']);
        txt.innerText = `%${p.percent} — ${p.value}/${p.max} adım`;
      } else if (p.stage === 'done') {
        _setPipelineStep('step-done', ['step-ai', 'step-gpu', 'step-post', 'step-done']);
        txt.innerText = '%100 — Tamamlandı!';
        es.close();
      }
    } catch { /* ignore */ }
  };
  return es;
}

async function generatePost() {
  const subject = document.getElementById('subject').value;
  const setting = document.getElementById('setting').value;
  const details = document.getElementById('details').value;
  const refInput = document.getElementById('reference_image');
  const controlType = document.getElementById('control_type').value;
  let referenceImage = null;
  if (refInput.files && refInput.files.length > 0) {
    referenceImage = await readFileAsBase64(refInput.files[0]);
  }

  const btn = document.getElementById('btn-generate');
  const skel = document.getElementById('stage-skeleton');
  btn.disabled = true;
  skel.classList.add('active');
  const es = startProgressStream();
  document.getElementById('genStatus').innerText = 'Prompt iyileştiriliyor ve RTX 5050 üzerinde üretiliyor...';

  try {
    const res = await fetch('/api/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        topic: subject,
        subject,
        setting,
        details,
        profile_id: document.getElementById('profile_id').value,
        aspect_ratio: document.getElementById('aspect_ratio').value,
        quality: document.getElementById('quality').value,
        shot_type: document.getElementById('shot_type').value,
        lens: document.getElementById('lens').value,
        lighting: document.getElementById('lighting').value,
        film_style: document.getElementById('film_style').value,
        overlay_title: document.getElementById('overlay_title').value,
        negative_prompt: document.getElementById('negative_prompt').value,
        control_type: controlType,
        reference_image: referenceImage,
        reference_filename: referenceImage ? null : selectedReferenceFilename,
        denoise: parseFloat(document.getElementById('denoise').value || '0.55'),
        platform: document.getElementById('platform').value,
        lang: document.getElementById('lang').value,
        llm_provider: document.getElementById('llm_provider').value,
        batch_count: parseInt(document.getElementById('batch_count').value || '1', 10),
        apply_logo: document.getElementById('apply_logo').checked,
        upscale: document.getElementById('upscale').checked
      })
    });
    const data = await res.json();
    if (!res.ok) {
      document.getElementById('genStatus').innerText = data.detail || 'Üretim hatası';
      showToast(data.detail || 'Üretim başarısız');
      return;
    }
    const name = data.image_path.split(/[\\/]/).pop();
    document.getElementById('stage-empty').style.display = 'none';
    const vid = document.getElementById('stage-video');
    vid.style.display = 'none';
    const img = document.getElementById('stage-img');
    img.src = `/outputs/${name}`;
    img.style.display = 'block';
    document.getElementById('stage-prompt').innerText = data.prompt;
    document.getElementById('stage-caption').innerText = data.caption;
    document.getElementById('stage-meta').style.display = 'block';
    document.getElementById('stage-approve').onclick = () => approvePost(data.id);
    document.getElementById('stage-ref').onclick = () => useAsReference(name);
    document.getElementById('genStatus').innerText = `${data.count || 1} adet kare üretildi!`;
    showToast(`${data.count || 1} adet kare hazır.`);
    loadPosts();
  } finally {
    es.close();
    btn.disabled = false;
    skel.classList.remove('active');
  }
}

async function generateVideo() {
  const subject = document.getElementById('subject').value;
  const setting = document.getElementById('setting').value;
  const details = document.getElementById('details').value;
  const withAudio = document.getElementById('video_with_audio').checked;
  const [vw, vh] = (document.getElementById('video_size').value || '768x512').split('x').map(Number);
  const vlen = parseInt(document.getElementById('video_length').value || '49', 10);
  const vfps = parseInt(document.getElementById('video_fps').value || '24', 10);

  const btn = document.getElementById('btn-generate-video');
  const skel = document.getElementById('stage-skeleton');
  btn.disabled = true;
  skel.classList.add('active');
  const es = startProgressStream();
  document.getElementById('genStatus').innerText = withAudio
    ? 'Yönetmen Ajanı sesli MP4 video üretiyor...'
    : 'LTX-Video RTX 5050 üzerinde video üretiyor...';

  try {
    const endpoint = withAudio ? '/api/v1/director/produce' : '/api/v1/video/generate';
    const payload = withAudio
      ? {
          topic: subject || 'modern studio',
          setting,
          details,
          reference_filename: selectedReferenceFilename,
          width: vw,
          height: vh,
          length: vlen,
          fps: vfps,
          lang: document.getElementById('lang').value,
          platform: document.getElementById('platform').value,
          llm_provider: document.getElementById('llm_provider').value
        }
      : {
          topic: subject,
          subject,
          setting,
          details,
          reference_filename: selectedReferenceFilename,
          width: vw,
          height: vh,
          length: vlen,
          fps: vfps,
          llm_provider: document.getElementById('llm_provider').value,
          platform: document.getElementById('platform').value,
          lang: document.getElementById('lang').value
        };

    const res = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (!res.ok) {
      document.getElementById('genStatus').innerText = data.detail || 'Video üretim hatası';
      showToast(data.detail || 'Video üretimi başarısız');
      return;
    }
    const name = data.video_path.split(/[\\/]/).pop();
    document.getElementById('stage-empty').style.display = 'none';
    const img = document.getElementById('stage-img');
    const vid = document.getElementById('stage-video');
    if (name.endsWith('.mp4')) {
      img.style.display = 'none';
      vid.src = `/outputs/${name}`;
      vid.style.display = 'block';
    } else {
      vid.style.display = 'none';
      img.src = `/outputs/${name}`;
      img.style.display = 'block';
    }
    document.getElementById('stage-prompt').innerText = data.prompt;
    document.getElementById('stage-caption').innerText = data.caption;
    document.getElementById('stage-meta').style.display = 'block';
    document.getElementById('stage-approve').onclick = () => approvePost(data.id);
    document.getElementById('genStatus').innerText = 'Video üretildi!';
    showToast('Video hazır.');
    loadPosts();
  } finally {
    es.close();
    btn.disabled = false;
    skel.classList.remove('active');
  }
}

async function saveSettings() {
  await fetch('/api/settings', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      schedule_times: document.getElementById('schedule_times').value,
      timezone: document.getElementById('timezone').value,
      auto_topic: document.getElementById('auto_topic').value,
      ig_user_id: document.getElementById('ig_user_id').value,
      fb_page_id: document.getElementById('fb_page_id').value,
      linkedin_author_urn: document.getElementById('linkedin_author_urn').value,
      auto_enabled: document.getElementById('auto_enabled').checked ? 'true' : 'false',
      brand_font: document.getElementById('brand_font').value,
      brand_logo_position: document.getElementById('brand_logo_position').value,
      brand_logo_scale: document.getElementById('brand_logo_scale').value,
      brand_logo_opacity: document.getElementById('brand_logo_opacity').value,
      brand_watermark_text: document.getElementById('brand_watermark_text').value,
      brand_title_color: document.getElementById('brand_title_color').value,
      brand_bar_color: document.getElementById('brand_bar_color').value
    })
  });
  showToast('Ayarlar kaydedildi.');
}

async function saveToken() {
  const ig_user_id = document.getElementById('ig_user_id').value;
  const ig_access_token = document.getElementById('ig_access_token').value;
  if (!ig_user_id || !ig_access_token) {
    showToast('Instagram User ID ve Access Token gerekli.');
    return;
  }
  await fetch('/api/settings/token', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ig_user_id, ig_access_token })
  });
  document.getElementById('ig_access_token').value = '';
  loadSettings();
  showToast('Token şifreli olarak kaydedildi.');
}

async function deleteToken() {
  await fetch('/api/settings/token', { method: 'DELETE' });
  loadSettings();
  showToast('Instagram token kaldırıldı.');
}

async function saveSecrets() {
  const openai_api_key = document.getElementById('openai_api_key').value;
  const anthropic_api_key = document.getElementById('anthropic_api_key').value;
  if (!openai_api_key && !anthropic_api_key) {
    showToast('Kaydedilecek en az bir API anahtarı girin.');
    return;
  }
  await fetch('/api/settings/secrets', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ openai_api_key, anthropic_api_key })
  });
  document.getElementById('openai_api_key').value = '';
  document.getElementById('anthropic_api_key').value = '';
  loadSettings();
  showToast('API anahtarları şifreli olarak kaydedildi.');
}

async function deleteSecretKey(name) {
  await fetch(`/api/settings/secrets/${name}`, { method: 'DELETE' });
  loadSettings();
  showToast('Anahtar kaldırıldı.');
}

async function saveSocialTokens() {
  const fb_access_token = document.getElementById('fb_access_token').value;
  const linkedin_access_token = document.getElementById('linkedin_access_token').value;
  const youtube_access_token = document.getElementById('youtube_access_token').value;
  if (!fb_access_token && !linkedin_access_token && !youtube_access_token) {
    showToast('Kaydedilecek en az bir sosyal medya tokenı girin.');
    return;
  }
  await fetch('/api/settings/secrets', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ fb_access_token, linkedin_access_token, youtube_access_token })
  });
  document.getElementById('fb_access_token').value = '';
  document.getElementById('linkedin_access_token').value = '';
  document.getElementById('youtube_access_token').value = '';
  loadSettings();
  showToast('Sosyal medya tokenları şifreli olarak kaydedildi.');
}

checkStatus();
setInterval(checkStatus, 10000);
loadSettings();
loadLogos();
loadPosts();
