'use strict';

const TOKEN_KEY = 'helii_token';
const LEGACY_TOKEN_KEY = 'jnl_token';

// ── State ─────────────────────────────────────────────────────────────────────
const S = {
  token: localStorage.getItem(TOKEN_KEY) || localStorage.getItem(LEGACY_TOKEN_KEY) || null,
  user: null,
  isRoot: false,
  docs: [],
  tags: [],
  activeTag: null,
  search: '',
  selectedId: null,
  selectedDoc: null,
  view: 'journal',
  editMode: false,
  editor: null,
  saving: false,
  saveTimer: null,
  vaultOk: true,
  adminUsers: [],
  adminNotice: null,
  modal: null,
};

// ── API ───────────────────────────────────────────────────────────────────────
const api = {
  async req(method, path, body, options = {}) {
    const opts = {
      method,
      headers: {
        'Content-Type': 'application/json',
        ...(S.token ? { Authorization: `Bearer ${S.token}` } : {}),
      },
      ...(body != null ? { body: JSON.stringify(body) } : {}),
    };
    const r = await fetch(`./api${path}`, opts);
    if (r.status === 401 && !options.keepSessionOn401) { logout(); return null; }
    if (r.status === 503) { S.vaultOk = false; renderApp(); return null; }
    S.vaultOk = true;
    if (r.status === 204 || r.headers.get('content-length') === '0') return {};
    const data = await r.json();
    return r.ok ? data : { ...data, error: true, status: r.status };
  },
  login: (u, p) => api.req('POST', '/auth/login', { username: u, password: p }, { keepSessionOn401: true }),
  logout: () => api.req('POST', '/auth/logout'),
  me: () => api.req('GET', '/auth/me'),
  changePassword: (old_password, new_password) => api.req('PUT', '/auth/password', { old_password, new_password }, { keepSessionOn401: true }),
  adminListUsers: () => api.req('GET', '/admin/users'),
  adminCreateUser: (username, password) => api.req('POST', '/admin/users', { username, password }),
  listDocs: (search, tag) => {
    const q = new URLSearchParams();
    if (search) q.set('search', search);
    if (tag) q.set('tag', tag);
    return api.req('GET', `/documents/?${q}`);
  },
  getDoc: id => api.req('GET', `/documents/${id}`),
  createDoc: data => api.req('POST', '/documents/', data),
  updateDoc: (id, data) => api.req('PUT', `/documents/${id}`, data),
  deleteDoc: id => api.req('DELETE', `/documents/${id}`),
  listTags: () => api.req('GET', '/documents/tags'),
  reload: () => api.req('POST', '/documents/reload'),
};

// ── Auth ──────────────────────────────────────────────────────────────────────
async function doLogin(username, password) {
  const res = await api.login(username, password);
  if (!res || !res.access_token) return false;
  S.token = res.access_token;
  S.isRoot = res.is_root || false;
  localStorage.setItem(TOKEN_KEY, S.token);
  localStorage.removeItem(LEGACY_TOKEN_KEY);
  const me = await api.me();
  S.user = me?.username || username;
  S.isRoot = me?.is_root || false;
  await loadDocs();
  renderApp();
  return true;
}

function logout() {
  api.logout().catch(() => {});
  S.token = null;
  S.user = null;
  S.isRoot = false;
  S.docs = [];
  S.adminUsers = [];
  S.adminNotice = null;
  S.selectedDoc = null;
  S.selectedId = null;
  S.view = 'journal';
  S.modal = null;
  S.editMode = false;
  destroyEditor();
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(LEGACY_TOKEN_KEY);
  renderApp();
}

// ── Data ops ──────────────────────────────────────────────────────────────────
async function loadDocs() {
  const [docs, tags] = await Promise.all([
    api.listDocs(S.search || null, S.activeTag),
    api.listTags(),
  ]);
  if (docs) S.docs = docs;
  if (tags) S.tags = tags;
}

async function selectDoc(id) {
  if (S.editMode) await saveCurrentDoc();
  destroyEditor();
  S.view = 'journal';
  S.editMode = false;
  S.selectedId = id;
  S.selectedDoc = null;
  renderApp();
  const doc = await api.getDoc(id);
  if (doc) {
    S.selectedDoc = doc;
    renderApp();
  }
}

async function createDoc() {
  if (S.editMode) await saveCurrentDoc();
  const doc = await api.createDoc({ title: 'Untitled', body: '', tags: [] });
  if (!doc) return;
  S.view = 'journal';
  S.docs.unshift({ id: doc.id, title: doc.title, tags: doc.tags, created_at: doc.created_at, updated_at: doc.updated_at });
  S.selectedId = doc.id;
  S.selectedDoc = doc;
  S.editMode = true;
  renderApp();
  setTimeout(initEditor, 50);
}

async function saveCurrentDoc() {
  if (!S.selectedDoc || !S.editMode) return;
  const body = S.editor ? S.editor.value() : S.selectedDoc.body;
  const title = document.getElementById('doc-title')?.value || S.selectedDoc.title;
  const updated = await api.updateDoc(S.selectedDoc.id, { title, body, tags: S.selectedDoc.tags });
  if (updated) {
    S.selectedDoc = updated;
    const idx = S.docs.findIndex(d => d.id === updated.id);
    if (idx !== -1) {
      S.docs[idx] = { id: updated.id, title: updated.title, tags: updated.tags, created_at: updated.created_at, updated_at: updated.updated_at };
    }
    showSaved();
  }
}

async function deleteCurrentDoc() {
  if (!S.selectedDoc) return;
  if (!confirm(`Delete "${S.selectedDoc.title}"? This cannot be undone.`)) return;
  await api.deleteDoc(S.selectedDoc.id);
  S.docs = S.docs.filter(d => d.id !== S.selectedDoc.id);
  S.selectedId = null;
  S.selectedDoc = null;
  destroyEditor();
  S.editMode = false;
  renderApp();
}

function toggleEdit() {
  if (!S.selectedDoc) return;
  if (S.editMode) {
    saveCurrentDoc().then(() => {
      S.editMode = false;
      destroyEditor();
      renderApp();
    });
  } else {
    S.editMode = true;
    renderApp();
    setTimeout(initEditor, 50);
  }
}

// ── Account + Admin ──────────────────────────────────────────────────────────
function showPasswordModal() {
  S.modal = 'password';
  renderModal();
}

function closeModal() {
  S.modal = null;
  renderModal();
}

async function changeOwnPassword() {
  const oldPassword = document.getElementById('pw-old')?.value || '';
  const newPassword = document.getElementById('pw-new')?.value || '';
  const confirm = document.getElementById('pw-confirm')?.value || '';
  const msg = document.getElementById('modal-msg');
  const btn = document.getElementById('pw-save');
  if (newPassword !== confirm) {
    msg.textContent = 'New passwords do not match.';
    msg.className = 'form-msg error';
    return;
  }
  if (newPassword.length < 8) {
    msg.textContent = 'Password must be at least 8 characters.';
    msg.className = 'form-msg error';
    return;
  }
  btn.disabled = true;
  const res = await api.changePassword(oldPassword, newPassword);
  btn.disabled = false;
  if (!res || res.error) {
    msg.textContent = res?.detail || 'Could not update password.';
    msg.className = 'form-msg error';
    return;
  }
  msg.textContent = 'Password updated.';
  msg.className = 'form-msg success';
  setTimeout(closeModal, 700);
}

async function openAdmin() {
  if (!S.isRoot) return;
  if (S.editMode) await saveCurrentDoc();
  destroyEditor();
  S.view = 'admin';
  S.editMode = false;
  S.adminNotice = null;
  await loadAdminUsers();
  renderApp();
}

async function loadAdminUsers() {
  const users = await api.adminListUsers();
  if (users && !users.error) S.adminUsers = users;
}

async function createAdminUser() {
  const usernameEl = document.getElementById('new-user');
  const passwordEl = document.getElementById('new-pass');
  const msg = document.getElementById('admin-msg');
  const username = usernameEl.value.trim();
  const password = passwordEl.value;
  S.adminNotice = null;
  if (!username || !password) return;
  if (password.length < 8) {
    msg.textContent = 'Temporary password must be at least 8 characters.';
    msg.className = 'form-msg error';
    return;
  }
  const res = await api.adminCreateUser(username, password);
  if (!res || res.error) {
    msg.textContent = res?.detail || 'Could not create user.';
    msg.className = 'form-msg error';
    return;
  }
  usernameEl.value = '';
  passwordEl.value = '';
  S.adminNotice = `Created ${username}.`;
  await loadAdminUsers();
  renderAdminMain();
}

// ── Editor ────────────────────────────────────────────────────────────────────
function initEditor() {
  destroyEditor();
  const el = document.getElementById('mde-area');
  if (!el) return;
  S.editor = new EasyMDE({
    element: el,
    initialValue: S.selectedDoc?.body || '',
    autofocus: true,
    spellChecker: false,
    toolbar: ['bold', 'italic', 'heading', '|', 'quote', 'unordered-list', 'ordered-list', '|', 'link', '|', 'preview', 'guide'],
    status: false,
    minHeight: '300px',
  });
  S.editor.codemirror.on('change', () => scheduleSave());
}

function destroyEditor() {
  if (S.editor) {
    try { S.editor.toTextArea(); } catch (_) {}
    S.editor = null;
  }
}

function scheduleSave() {
  clearTimeout(S.saveTimer);
  S.saveTimer = setTimeout(saveCurrentDoc, 1500);
}

function showSaved() {
  const el = document.getElementById('save-ind');
  if (!el) return;
  el.textContent = 'Saved';
  el.className = 'save-indicator saved';
  setTimeout(() => { if (el) { el.textContent = ''; el.className = 'save-indicator'; } }, 2000);
}

// ── Tags ──────────────────────────────────────────────────────────────────────
function addTag(e) {
  if (e.key !== 'Enter') return;
  const val = e.target.value.trim().toLowerCase().replace(/\s+/g, '-');
  if (!val || !S.selectedDoc) return;
  if (!S.selectedDoc.tags.includes(val)) {
    S.selectedDoc.tags.push(val);
    renderToolbar();
  }
  e.target.value = '';
}

function removeTag(tag) {
  if (!S.selectedDoc) return;
  S.selectedDoc.tags = S.selectedDoc.tags.filter(t => t !== tag);
  renderToolbar();
}

// ── Search ────────────────────────────────────────────────────────────────────
let searchTimer = null;
function onSearch(val) {
  S.search = val;
  clearTimeout(searchTimer);
  searchTimer = setTimeout(async () => {
    await loadDocs();
    renderSidebar();
  }, 300);
}

async function filterByTag(tag) {
  S.activeTag = S.activeTag === tag ? null : tag;
  S.search = '';
  document.getElementById('sidebar-search').value = '';
  await loadDocs();
  renderSidebar();
}

// ── Render ────────────────────────────────────────────────────────────────────
function renderApp() {
  if (!S.token) { renderLogin(); return; }
  document.getElementById('app').innerHTML = `
    <div class="layout">
      <aside class="sidebar" id="sidebar"></aside>
      <main class="main" id="main"></main>
    </div>
    <div id="modal-root"></div>`;
  renderSidebar();
  renderMain();
  renderModal();
}

function renderLogin() {
  document.getElementById('app').innerHTML = `
    <div class="login-wrap">
      <div class="login-box">
        <h1>hélii</h1>
        <p>Your private encrypted journal</p>
        <div class="field">
          <label>Username</label>
          <input id="ln-user" type="text" autocomplete="username" />
        </div>
        <div class="field">
          <label>Password</label>
          <input id="ln-pass" type="password" autocomplete="current-password" />
        </div>
        <button class="btn-primary" id="ln-btn">Sign in</button>
        <div class="error-msg" id="ln-err"></div>
      </div>
    </div>`;

  const doLogin_ = async () => {
    const u = document.getElementById('ln-user').value.trim();
    const p = document.getElementById('ln-pass').value;
    const btn = document.getElementById('ln-btn');
    if (!u || !p) return;
    btn.disabled = true; btn.textContent = 'Signing in…';
    const ok = await doLogin(u, p);
    if (!ok) {
      document.getElementById('ln-err').textContent = 'Invalid username or password.';
      btn.disabled = false; btn.textContent = 'Sign in';
    }
  };

  document.getElementById('ln-btn').addEventListener('click', doLogin_);
  document.getElementById('ln-pass').addEventListener('keydown', e => e.key === 'Enter' && doLogin_());
  setTimeout(() => document.getElementById('ln-user')?.focus(), 50);
}

function renderSidebar() {
  const sb = document.getElementById('sidebar');
  if (!sb) return;
  sb.innerHTML = `
    <div class="sidebar-header">
      <h2>hélii</h2>
      <div class="user">${esc(S.user || '')}</div>
    </div>
    <div class="search-box">
      <input id="sidebar-search" type="search" placeholder="Search…" value="${esc(S.search)}" />
    </div>
    ${S.tags.length ? `
    <div class="tags-section">
      <div class="tags-label">Tags</div>
      <div class="tags-list">
        ${S.tags.map(t => `<span class="tag-chip${S.activeTag === t ? ' active' : ''}" data-tag="${esc(t)}">#${esc(t)}</span>`).join('')}
      </div>
    </div>` : ''}
    <div class="doc-list">
      ${S.docs.length === 0
        ? `<div class="empty-list">No entries found</div>`
        : S.docs.map(d => `
          <div class="doc-item${S.selectedId === d.id ? ' active' : ''}" data-id="${d.id}">
            <div class="doc-item-title">${esc(d.title)}</div>
            <div class="doc-item-meta">${fmtDate(d.updated_at)}</div>
            ${d.tags.length ? `<div class="doc-item-tags">${d.tags.map(t => `<span class="doc-item-tag">${esc(t)}</span>`).join('')}</div>` : ''}
          </div>`).join('')}
    </div>
    <div class="sidebar-footer">
      <button class="btn-sm new" id="btn-new">+ New</button>
      <button class="btn-sm" id="btn-account">Account</button>
      ${S.isRoot ? `<button class="btn-sm${S.view === 'admin' ? ' active' : ''}" id="btn-admin">Admin</button>` : ''}
      <button class="btn-sm danger" id="btn-logout">Sign out</button>
    </div>`;

  document.getElementById('sidebar-search').addEventListener('input', e => onSearch(e.target.value));
  document.getElementById('btn-new').addEventListener('click', createDoc);
  document.getElementById('btn-account').addEventListener('click', showPasswordModal);
  document.getElementById('btn-admin')?.addEventListener('click', openAdmin);
  document.getElementById('btn-logout').addEventListener('click', logout);
  sb.querySelectorAll('.doc-item').forEach(el => el.addEventListener('click', () => selectDoc(el.dataset.id)));
  sb.querySelectorAll('.tag-chip').forEach(el => el.addEventListener('click', () => filterByTag(el.dataset.tag)));
}

function renderMain() {
  const main = document.getElementById('main');
  if (!main) return;

  if (!S.vaultOk) {
    main.innerHTML = `
      <div class="vault-banner">
        Vault is locked — unlock Cryptomator to access your journal
        <button onclick="retryVault()">Retry</button>
      </div>
      <div class="doc-empty">No vault connection</div>`;
    return;
  }

  if (S.view === 'admin') {
    renderAdminMain();
    return;
  }

  if (!S.selectedDoc) {
    main.innerHTML = `<div class="doc-empty">Select an entry or create a new one</div>`;
    return;
  }

  main.innerHTML = `
    <div class="doc-toolbar" id="doc-toolbar"></div>
    <div class="doc-content" id="doc-content"></div>`;

  renderToolbar();
  renderContent();
}

function renderToolbar() {
  const tb = document.getElementById('doc-toolbar');
  if (!tb || !S.selectedDoc) return;
  tb.innerHTML = `
    <input id="doc-title" class="doc-title-input" type="text" value="${esc(S.selectedDoc.title)}" ${S.editMode ? '' : 'readonly'} />
    <div class="tag-editor">
      ${S.selectedDoc.tags.map(t => `<span class="tag-chip${S.editMode ? ' removable' : ''}" data-tag="${esc(t)}">#${esc(t)}</span>`).join('')}
      ${S.editMode ? `<input class="tag-input" id="tag-input" type="text" placeholder="add tag…" />` : ''}
    </div>
    <span class="save-indicator" id="save-ind"></span>
    <button class="lock-toggle${S.editMode ? ' unlocked' : ''}" id="btn-lock">
      <span class="lock-icon">${S.editMode ? '✎' : '🔒'}</span>
      ${S.editMode ? 'Editing' : 'Read only'}
    </button>
    <button class="btn-del" id="btn-del" title="Delete entry">✕</button>`;

  document.getElementById('btn-lock').addEventListener('click', toggleEdit);
  document.getElementById('btn-del').addEventListener('click', deleteCurrentDoc);
  document.getElementById('doc-title').addEventListener('blur', async e => {
    if (S.editMode && S.selectedDoc) {
      S.selectedDoc.title = e.target.value;
    }
  });

  if (S.editMode) {
    document.getElementById('tag-input')?.addEventListener('keydown', addTag);
    tb.querySelectorAll('.tag-chip.removable').forEach(el =>
      el.addEventListener('click', () => removeTag(el.dataset.tag))
    );
  }
}

function renderContent() {
  const content = document.getElementById('doc-content');
  if (!content || !S.selectedDoc) return;

  if (S.editMode) {
    content.innerHTML = `<textarea id="mde-area"></textarea>`;
    setTimeout(initEditor, 30);
  } else {
    const html = marked.parse(S.selectedDoc.body || '');
    content.innerHTML = `<div class="md-render">${html}</div>`;
  }
}

function renderAdminMain() {
  const main = document.getElementById('main');
  if (!main) return;
  main.innerHTML = `
    <div class="admin-view">
      <div class="admin-header">
        <h1>Admin</h1>
        <button class="btn-sm" id="admin-refresh">Refresh</button>
      </div>
      <section class="admin-section">
        <h2>Users</h2>
        <div class="user-table">
          ${S.adminUsers.length === 0
            ? `<div class="empty-list">No users found</div>`
            : S.adminUsers.map(u => `
              <div class="user-row">
                <div>
                  <div class="user-name">${esc(u.username)}</div>
                  <div class="user-role">${u.is_root ? 'Root account' : 'Regular account'}</div>
                </div>
                <span class="role-pill${u.is_root ? ' root' : ''}">${u.is_root ? 'root' : 'user'}</span>
              </div>`).join('')}
        </div>
      </section>
      <section class="admin-section">
        <h2>Create User</h2>
        <div class="inline-form">
          <input id="new-user" type="text" placeholder="Username" autocomplete="off" />
          <input id="new-pass" type="password" placeholder="Temporary password" autocomplete="new-password" />
          <button class="btn-primary inline" id="create-user">Create</button>
        </div>
        <div class="form-msg${S.adminNotice ? ' success' : ''}" id="admin-msg">${esc(S.adminNotice || '')}</div>
      </section>
    </div>`;

  document.getElementById('admin-refresh').addEventListener('click', async () => {
    await loadAdminUsers();
    renderAdminMain();
  });
  document.getElementById('create-user').addEventListener('click', createAdminUser);
  document.getElementById('new-pass').addEventListener('keydown', e => e.key === 'Enter' && createAdminUser());
}

function renderModal() {
  const root = document.getElementById('modal-root');
  if (!root) return;
  if (S.modal !== 'password') {
    root.innerHTML = '';
    return;
  }
  root.innerHTML = `
    <div class="modal-backdrop">
      <div class="modal">
        <div class="modal-head">
          <h2>Change Password</h2>
          <button class="icon-btn" id="modal-close" title="Close">x</button>
        </div>
        <div class="field">
          <label>Current password</label>
          <input id="pw-old" type="password" autocomplete="current-password" />
        </div>
        <div class="field">
          <label>New password</label>
          <input id="pw-new" type="password" autocomplete="new-password" />
        </div>
        <div class="field">
          <label>Confirm new password</label>
          <input id="pw-confirm" type="password" autocomplete="new-password" />
        </div>
        <div class="form-msg" id="modal-msg"></div>
        <div class="modal-actions">
          <button class="btn-sm" id="pw-cancel">Cancel</button>
          <button class="btn-primary inline" id="pw-save">Update</button>
        </div>
      </div>
    </div>`;

  document.getElementById('modal-close').addEventListener('click', closeModal);
  document.getElementById('pw-cancel').addEventListener('click', closeModal);
  document.getElementById('pw-save').addEventListener('click', changeOwnPassword);
  document.getElementById('pw-confirm').addEventListener('keydown', e => e.key === 'Enter' && changeOwnPassword());
  setTimeout(() => document.getElementById('pw-old')?.focus(), 30);
}

// ── Helpers ───────────────────────────────────────────────────────────────────
async function retryVault() {
  await api.reload();
  await loadDocs();
  renderApp();
}

function esc(s) {
  return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
}

function fmtDate(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

// ── Boot ──────────────────────────────────────────────────────────────────────
(async () => {
  if (S.token) {
    const me = await api.me();
    if (me?.username) {
      S.user = me.username;
      S.isRoot = me.is_root || false;
      await loadDocs();
    } else {
      S.token = null;
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(LEGACY_TOKEN_KEY);
    }
  }
  renderApp();
})();
