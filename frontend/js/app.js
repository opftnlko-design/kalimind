const API_BASE = window.location.origin;
let currentTab = 'dashboard';
let currentConversationId = null;
let currentTerminalId = null;
let terminalCount = 0;
let currentFilePath = null;
let isStreaming = false;

function apiUrl(path) { return `${API_BASE}/api${path}`; }

async function api(method, path, body = null) {
  const opts = { method, headers: { 'Content-Type': 'application/json' } };
  if (body) opts.body = JSON.stringify(body);
  try {
    const res = await fetch(apiUrl(path), opts);
    if (method === 'DELETE') return { success: true };
    if (res.headers.get('content-type')?.includes('text/event-stream')) return res;
    return await res.json();
  } catch (e) { console.error('API error:', e); return { error: e.message }; }
}

// ─── Tab System ────────────────────────────────────────────────

function switchTab(tab) {
  currentTab = tab;
  document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(el => el.classList.remove('active'));
  document.getElementById(`tab-${tab}`)?.classList.add('active');
  document.querySelector(`.nav-item[data-tab="${tab}"]`)?.classList.add('active');
  if (tab === 'dashboard') refreshDashboard();
  if (tab === 'files') refreshFileList();
  if (tab === 'projects') refreshProjects();
  if (tab === 'plugins') discoverPlugins();
  if (tab === 'extensions') loadExtensions();
  if (tab === 'memory') loadMemory();
}

// ─── Chat ──────────────────────────────────────────────────────

async function sendMessage() {
  const input = document.getElementById('chatInput');
  const msg = input.value.trim();
  if (!msg || isStreaming) return;
  input.value = '';
  isStreaming = true;

  addChatMessage('user', msg);
  const msgDiv = addChatMessage('ai', '...');
  const msgContent = msgDiv.querySelector('.msg-content');

  if (!currentConversationId) {
    const res = await api('POST', '/chat/conversation', { title: msg.slice(0, 50) });
    currentConversationId = res.id;
  }

  try {
    const res = await fetch(apiUrl(`/chat?message=${encodeURIComponent(msg)}&conversation_id=${currentConversationId || ''}&project_id=&stream=true`));
    if (res.headers.get('content-type')?.includes('text/event-stream')) {
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let full = '';
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        full += decoder.decode(value, { stream: true });
        msgContent.textContent = full;
        msgDiv.scrollIntoView({ behavior: 'smooth', block: 'end' });
      }
    } else {
      const data = await res.json();
      msgContent.textContent = data.response || 'Error';
    }
  } catch (e) {
    msgContent.textContent = `Error: ${e.message}`;
  }

  isStreaming = false;
  updateTokenDisplay();
}

function addChatMessage(role, content) {
  const container = document.getElementById('chatMessages');
  const div = document.createElement('div');
  div.className = `message ${role}`;
  div.innerHTML = `<div class="msg-content">${content}</div>`;
  container.appendChild(div);
  container.scrollTop = container.scrollHeight;
  return div;
}

async function newConversation() {
  currentConversationId = null;
  document.getElementById('chatMessages').innerHTML =
    `<div class="message ai"><div class="msg-content">Hello! I'm KaliMind, your AI assistant for Kali Linux. How can I help you today?</div></div>`;
  updateTokenDisplay();
}

async function updateTokenDisplay() {
  const usage = await api('GET', '/chat/usage');
  const el = document.getElementById('tokenDisplay');
  if (usage) el.textContent = `${usage.total_tokens || 0} tokens | $${usage.estimated_cost || 0}`;
}

// ─── Dashboard ─────────────────────────────────────────────────

async function refreshDashboard() {
  try {
    const status = await api('GET', '/system/status');
    if (!status) return;
    document.getElementById('cpuValue').textContent = `${status.cpu || 0}%`;
    document.getElementById('cpuBar').style.width = `${status.cpu || 0}%`;
    if (status.memory) {
      document.getElementById('ramValue').textContent = `${status.memory.percent || 0}%`;
      document.getElementById('ramBar').style.width = `${status.memory.percent || 0}%`;
    }
    if (status.disk) {
      document.getElementById('diskValue').textContent = `${status.disk.percent || 0}%`;
      document.getElementById('diskBar').style.width = `${status.disk.percent || 0}%`;
    }
    document.getElementById('procValue').textContent = status.processes || 0;
    if (status.network) {
      document.getElementById('netUp').textContent = formatBytes(status.network.bytes_sent || 0);
      document.getElementById('netDown').textContent = formatBytes(status.network.bytes_recv || 0);
    }
    if (status.gpu) {
      document.getElementById('gpuValue').textContent = `${status.gpu.name}: ${status.gpu.load.toFixed(1)}%`;
    }
    if (status.battery) {
      document.getElementById('battValue').textContent = `${status.battery.percent}%${status.battery.power_plugged ? ' (AC)' : ''}`;
    }
    document.getElementById('dashboardTime').textContent = new Date().toLocaleString();
  } catch (e) { console.error('Dashboard error:', e); }

  const ws = await api('GET', '/workspace');
  const el = document.getElementById('recentProjects');
  if (ws?.recent_projects?.length) {
    el.innerHTML = ws.recent_projects.map(p =>
      `<div class="project-card" onclick="openProject('${p.id}')">
        <h3>${p.name}</h3>
        <div class="project-lang">${p.language}</div>
        <div class="project-meta">${new Date(p.updated_at).toLocaleDateString()}</div>
      </div>`
    ).join('');
  }
}

// ─── Terminal ──────────────────────────────────────────────────

async function newTerminal() {
  terminalCount++;
  const res = await api('POST', '/terminal/session', {});
  const id = res.id || `term-${terminalCount}`;
  currentTerminalId = id;

  const tabs = document.getElementById('terminalTabs');
  tabs.innerHTML = '';
  const tab = document.createElement('span');
  tab.className = 'term-tab active';
  tab.textContent = `Terminal ${terminalCount}`;
  tab.onclick = () => switchTermTab(terminalCount - 1);
  tabs.appendChild(tab);

  document.getElementById('terminalOutput').innerHTML =
    `<div class="term-line"><span class="term-prompt">kalimind@kali:~$</span> Terminal ${terminalCount} ready</div>`;
  document.getElementById('terminalInput').value = '';
  document.getElementById('terminalInput').focus();
}

function switchTermTab(idx) {
  document.querySelectorAll('.term-tab').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('.term-tab')[idx]?.classList.add('active');
}

async function executeTerminalCommand() {
  const input = document.getElementById('terminalInput');
  const cmd = input.value.trim();
  if (!cmd) return;
  input.value = '';

  const output = document.getElementById('terminalOutput');
  output.innerHTML += `<div class="term-line"><span class="term-prompt">$</span> ${escapeHtml(cmd)}</div>`;

  const result = await api('POST', '/terminal/execute', { command: cmd });
  if (result.output) {
    output.innerHTML += `<div class="term-line">${escapeHtml(result.output.slice(0, 2000))}</div>`;
  }
  if (result.error_detected) {
    output.innerHTML += `<div class="term-line" style="color: var(--danger)">⚠ Exit code: ${result.exit_code}</div>`;
  }
  output.scrollTop = output.scrollHeight;
}

function clearTerminal() {
  document.getElementById('terminalOutput').innerHTML =
    `<div class="term-line"><span class="term-prompt">kalimind@kali:~$</span> <span class="term-cursor">&#x2588;</span></div>`;
}

// ─── File Manager ──────────────────────────────────────────────

let currentDir = '/';

async function refreshFileList(dir) {
  if (dir) currentDir = dir;
  document.getElementById('currentPath').textContent = currentDir;
  const data = await api('GET', `/files/list?path=${encodeURIComponent(currentDir)}`);
  const el = document.getElementById('fileList');
  if (data.error || !data.entries) {
    el.innerHTML = `<p class="muted">${data.error || 'No files'}</p>`;
    return;
  }
  el.innerHTML = data.entries.map(f => `
    <div class="file-item" ondblclick="${f.type === 'directory' ? `refreshFileList('${escapePath(f.path)}')` : `openFileEditor('${escapePath(f.path)}')`}">
      <div class="file-item-name">
        <span class="file-item-icon ${f.type === 'directory' ? 'dir' : 'file'}">${f.type === 'directory' ? '&#x1F4C1;' : '&#x1F4C4;'}</span>
        <span>${f.name}</span>
      </div>
      <div class="file-item-size">${f.type === 'file' ? formatBytes(f.size) : ''}</div>
      <div class="file-item-actions">
        <button class="btn btn-sm" onclick="event.stopPropagation();deleteFileItem('${escapePath(f.path)}')">&#x1F5D1;</button>
      </div>
    </div>
  `).join('');
}

function escapePath(p) { return p.replace(/\\/g, '\\\\').replace(/'/g, "\\'"); }

function showNewFileDialog() {
  showModal('New File', `
    <label>File Name</label><input type="text" id="newFileName" placeholder="file.txt">
    <label>Directory</label><input type="text" id="newFileDir" value="${currentDir}">
    <button class="btn btn-primary" onclick="createNewFile()">Create</button>
  `);
}

function showNewDirDialog() {
  showModal('New Folder', `
    <label>Folder Name</label><input type="text" id="newDirName" placeholder="new_folder">
    <label>Directory</label><input type="text" id="newDirParent" value="${currentDir}">
    <button class="btn btn-primary" onclick="createNewDir()">Create</button>
  `);
}

async function createNewFile() {
  const name = document.getElementById('newFileName').value;
  const dir = document.getElementById('newFileDir').value;
  const res = await api('POST', '/files/create', { path: `${dir}/${name}` });
  closeModal();
  refreshFileList(dir);
}

async function createNewDir() {
  const name = document.getElementById('newDirName').value;
  const dir = document.getElementById('newDirParent').value;
  await api('POST', '/files/mkdir', { path: `${dir}/${name}` });
  closeModal();
  refreshFileList(dir);
}

async function deleteFileItem(path) {
  if (!confirm(`Delete ${path}?`)) return;
  await api('POST', '/files/delete', { path });
  refreshFileList();
}

// ─── Code Editor ───────────────────────────────────────────────

async function openFileEditor(path) {
  currentFilePath = path;
  const data = await api('GET', `/files/read?path=${encodeURIComponent(path)}`);
  if (data.error) { alert(data.error); return; }
  document.getElementById('codeEditor').value = data.content || '';
  document.getElementById('editorFileInfo').textContent = data.name || path;
  switchTab('code');
}

async function saveFile() {
  if (!currentFilePath) { alert('No file open'); return; }
  const content = document.getElementById('codeEditor').value;
  const res = await api('POST', '/files/write', { path: currentFilePath, content });
  if (res.success) { showStatus('File saved'); } else { alert(res.error); }
}

async function compileCurrentFile() {
  if (!currentFilePath) { alert('No file open'); return; }
  switchTab('compiler');
  document.getElementById('compilePath').value = currentFilePath;
  detectAndCompile();
}

async function runCurrentFile() {
  if (!currentFilePath) { alert('No file open'); return; }
  const res = await api('POST', '/terminal/execute', { command: `python3 "${currentFilePath}"` });
  showModal('Output', `<pre style="background:var(--bg-terminal);padding:12px;border-radius:6px;max-height:400px;overflow-y:auto">${escapeHtml(res.output || 'No output')}</pre>`);
}

function formatCode() {
  const editor = document.getElementById('codeEditor');
  try {
    const val = editor.value;
    const lines = val.split('\n').filter(l => l.trim());
    const depth = lines.reduce((acc, l) => {
      const trimmed = l.trimStart();
      if (trimmed.startsWith('}') || trimmed.startsWith(')') || trimmed.startsWith(']')) acc = Math.max(0, acc - 1);
      const line = '  '.repeat(acc) + trimmed;
      if (trimmed.endsWith('{') || trimmed.endsWith('(') || trimmed.endsWith('[') || trimmed.endsWith(':')) acc++;
      return acc;
    }, 0);
    editor.value = lines.map((l, i) => {
      if (i === 0) return l.trimStart();
      return l;
    }).join('\n');
  } catch (e) { /* ignore */ }
}

// ─── Projects ──────────────────────────────────────────────────

async function refreshProjects() {
  const data = await api('GET', '/projects');
  const el = document.getElementById('projectList');
  if (!data.projects?.length) { el.innerHTML = '<p class="muted">No projects yet</p>'; return; }
  el.innerHTML = data.projects.map(p => `
    <div class="project-card" onclick="openProject('${p.id}')">
      <h3>${p.name}</h3>
      <div class="project-lang">${p.language || 'N/A'}</div>
      <div class="project-desc">${p.description || ''}</div>
      <div class="project-meta">${new Date(p.updated_at).toLocaleDateString()} ${p.pinned ? '&#x1F4CC;' : ''}</div>
    </div>
  `).join('');
}

function showNewProjectDialog() {
  showModal('New Project', `
    <label>Name</label><input type="text" id="projName" placeholder="my-project">
    <label>Language</label><select id="projLang">
      <option value="python">Python</option><option value="c">C</option><option value="cpp">C++</option>
      <option value="rust">Rust</option><option value="go">Go</option><option value="node">Node.js</option>
      <option value="bash">Bash</option>
    </select>
    <label>Template</label><select id="projTemplate">
      <option value="">None</option>
      <option value="python">Python</option><option value="c">C</option><option value="cpp">C++</option>
      <option value="rust">Rust</option><option value="go">Go</option><option value="node">Node.js</option>
      <option value="bash">Bash</option>
    </select>
    <label>Description</label><textarea id="projDesc" placeholder="Optional description"></textarea>
    <button class="btn btn-primary" onclick="createNewProject()">Create</button>
  `);
}

async function createNewProject() {
  const data = {
    name: document.getElementById('projName').value,
    language: document.getElementById('projLang').value,
    template: document.getElementById('projTemplate').value,
    description: document.getElementById('projDesc').value,
  };
  const res = await api('POST', '/projects/create', data);
  closeModal();
  refreshProjects();
  if (res.id) { openProject(res.id); }
}

async function openProject(id) {
  const data = await api('GET', `/projects/${id}`);
  if (data.error) { alert(data.error); return; }
  showModal(`Project: ${data.name}`, `
    <p><strong>Path:</strong> ${data.path}</p>
    <p><strong>Language:</strong> ${data.language}</p>
    <p><strong>Description:</strong> ${data.description || 'None'}</p>
    <div style="margin-top:12px;display:flex;gap:8px">
      <button class="btn btn-sm" onclick="switchTab('files');refreshFileList('${data.path}');closeModal()">Open Files</button>
      <button class="btn btn-sm" onclick="switchTab('code');closeModal()">Open Editor</button>
      <button class="btn btn-sm btn-danger" onclick="deleteProject('${id}')">Delete</button>
    </div>
  `);
}

async function deleteProject(id) {
  if (!confirm('Delete project permanently?')) return;
  await api('DELETE', `/projects/${id}`);
  closeModal();
  refreshProjects();
}

// ─── Compiler ──────────────────────────────────────────────────

async function detectAndCompile() {
  const path = document.getElementById('compilePath').value;
  if (!path) { alert('Enter a file path'); return; }
  const el = document.getElementById('compilerOutput');
  el.innerHTML = 'Compiling...';

  const res = await api('POST', '/compiler/compile', { file_path: path });
  if (res.success) {
    el.innerHTML = `<span style="color:var(--success)">&#x2705; Compilation successful!</span>\n\nLanguage: ${res.language}\nBinary: ${res.binary_path}`;
  } else {
    el.innerHTML = `<span style="color:var(--danger)">&#x274C; ${res.error}</span>\n\n${escapeHtml(res.output || '')}`;
    if (res.language && res.missing_deps) {
      el.innerHTML += `\n\n<button class="btn btn-sm" onclick="installCompiler('${res.language}')">Install ${res.language} compiler</button>`;
    }
  }
}

async function installCompiler(lang) {
  const el = document.getElementById('compilerOutput');
  el.innerHTML += `\nInstalling ${lang} compiler...`;
  const res = await api('POST', '/compiler/install', { language: lang });
  el.innerHTML += `\n${res.success ? 'Installed!' : 'Failed: ' + (res.error || res.output)}`;
}

function browseCompileFile() {
  document.getElementById('compilePath').value = currentFilePath || '';
}

// ─── Network ───────────────────────────────────────────────────

async function runPing() {
  const host = document.getElementById('pingHost').value;
  const res = await api('GET', `/network/ping?host=${encodeURIComponent(host)}`);
  document.getElementById('pingResult').textContent = res.output || res.error || 'No response';
}

async function runDNS() {
  const domain = document.getElementById('dnsDomain').value;
  const res = await api('GET', `/network/dns?domain=${encodeURIComponent(domain)}`);
  document.getElementById('dnsResult').textContent = res.output || res.error || 'No response';
}

async function runPortScan() {
  const host = document.getElementById('scanHost').value;
  const res = await api('GET', `/network/ports?host=${encodeURIComponent(host)}`);
  if (res.open_ports?.length) {
    document.getElementById('scanResult').textContent = res.open_ports.map(p => `Port ${p.port}: ${p.service} (${p.state})`).join('\n');
  } else {
    document.getElementById('scanResult').textContent = 'No open ports found';
  }
}

async function checkFirewall() {
  const res = await api('GET', '/network/firewall');
  document.getElementById('fwResult').textContent = res.ufw || res.iptables || res.error || 'No data';
}

// ─── Forensics ─────────────────────────────────────────────────

async function computeHash() {
  const path = document.getElementById('hashPath').value;
  const res = await api('POST', '/forensics/hash', { path });
  document.getElementById('hashResult').textContent = JSON.stringify(res, null, 2);
}

async function runStrings() {
  const path = document.getElementById('stringsPath').value;
  const res = await api('POST', '/forensics/strings', { path });
  document.getElementById('stringsResult').textContent =
    `Total strings: ${res.total_strings}\nURLs: ${(res.urls || []).join(', ')}\nIPs: ${(res.ips || []).join(', ')}`;
}

async function runHexDump() {
  const path = document.getElementById('hexPath').value;
  const res = await api('POST', '/forensics/hexdump', { path });
  document.getElementById('hexResult').textContent = res.dump || res.error || 'No data';
}

// ─── Reverse Engineering ───────────────────────────────────────

async function getBinaryInfo() {
  const path = document.getElementById('rePath').value;
  const res = await api('GET', `/reverse/info?path=${encodeURIComponent(path)}`);
  document.getElementById('reResult').textContent = JSON.stringify(res, null, 2);
}

async function disassembleBin() {
  const path = document.getElementById('disasmPath').value;
  const res = await api('GET', `/reverse/disassemble?path=${encodeURIComponent(path)}`);
  document.getElementById('disasmResult').textContent = res.disassembly || res.error || 'No data';
}

// ─── Malware ───────────────────────────────────────────────────

async function runMalwareStatic() {
  const path = document.getElementById('malPath').value;
  const res = await api('POST', '/malware/static', { path });
  document.getElementById('malResult').textContent = JSON.stringify(res, null, 2);
}

async function generateYara() {
  const path = document.getElementById('yaraPath').value;
  const res = await api('POST', '/malware/yara', { path });
  document.getElementById('yaraResult').textContent = res.yara_rule || res.error || 'No data';
}

async function extractIOC() {
  const path = document.getElementById('iocPath').value;
  const res = await api('POST', '/malware/ioc', { path });
  document.getElementById('iocResult').textContent = JSON.stringify(res, null, 2);
}

// ─── Plugins ───────────────────────────────────────────────────

async function discoverPlugins() {
  const res = await api('POST', '/plugins/discover');
  const el = document.getElementById('pluginList');
  if (!res.plugins?.length) { el.innerHTML = '<p class="muted">No plugins found</p>'; return; }
  el.innerHTML = res.plugins.map(p => `
    <div class="plugin-item">
      <div>
        <div class="plugin-name">${p.name}</div>
        <div class="plugin-version">v${p.version} - ${p.description || ''}</div>
        <div class="plugin-badge ${p.enabled ? 'enabled' : 'disabled'}">${p.enabled ? 'Active' : 'Inactive'}</div>
      </div>
      <div>
        <button class="btn btn-sm" onclick="togglePlugin('${p.name}', ${!p.enabled})">${p.enabled ? 'Deactivate' : 'Activate'}</button>
      </div>
    </div>
  `).join('');
}

async function togglePlugin(name, activate) {
  await api('POST', `/plugins/${name}/${activate ? 'activate' : 'deactivate'}`);
  discoverPlugins();
}

// ─── Extensions ────────────────────────────────────────────────

async function loadExtensions() {
  const res = await api('GET', '/extensions');
  const avail = await api('GET', '/extensions/available');
  const el = document.getElementById('extensionList');
  let html = '<h4 style="margin-bottom:8px">Installed</h4>';
  if (res.extensions?.length) {
    html += res.extensions.map(e => `
      <div class="ext-item">
        <div><div class="ext-name">${e.name}</div><div class="ext-version">v${e.version}</div></div>
        <div class="ext-badge ${e.enabled ? 'enabled' : 'disabled'}">${e.enabled ? 'Enabled' : 'Disabled'}</div>
      </div>
    `).join('');
  } else {
    html += '<p class="muted">No extensions installed</p>';
  }
  if (avail.extensions?.length) {
    html += '<h4 style="margin:12px 0 8px">Available</h4>';
    html += avail.extensions.map(e => `
      <div class="ext-item">
        <div><div class="ext-name">${e.name}</div><div class="ext-version">${e.description}</div></div>
        <div><button class="btn btn-sm" onclick="installExtension('${e.name}')">Install</button></div>
      </div>
    `).join('');
  }
  el.innerHTML = html;
}

async function installExtension(name) {
  await api('POST', '/extensions/install', { name, version: '1.0.0' });
  loadExtensions();
}

// ─── Memory ────────────────────────────────────────────────────

async function loadMemory() {
  const res = await api('GET', '/memory/all');
  const el = document.getElementById('memoryList');
  if (!res.memory?.length) { el.innerHTML = '<p class="muted">No memory entries</p>'; return; }
  el.innerHTML = res.memory.map(m => `
    <div class="mem-item">
      <div class="mem-key">${escapeHtml(m.key)}</div>
      <div class="mem-value">${escapeHtml(m.value || '').slice(0, 200)}</div>
      <div class="mem-type">${m.type} | ${new Date(m.updated_at).toLocaleString()}</div>
    </div>
  `).join('');
}

async function searchMemory() {
  const query = document.getElementById('memSearch').value;
  if (!query) { loadMemory(); return; }
  const res = await api('GET', `/memory/search?query=${encodeURIComponent(query)}`);
  const el = document.getElementById('memoryList');
  if (!res.results?.length) { el.innerHTML = '<p class="muted">No results</p>'; return; }
  el.innerHTML = res.results.map(m => `
    <div class="mem-item">
      <div class="mem-key">${escapeHtml(m.key)}</div>
      <div class="mem-value">${escapeHtml(m.value || '').slice(0, 200)}</div>
      <div class="mem-type">${m.type}</div>
    </div>
  `).join('');
}

// ─── Settings ──────────────────────────────────────────────────

async function loadSettings() {
  const cfg = await api('GET', '/config');
  if (!cfg) return;

  const keyInput = document.getElementById('apiKey');
  keyInput.placeholder = cfg.gemini_api_key === '***' ? 'API key is set' : 'Enter your Gemini API key';

  document.getElementById('temperature').value = cfg.temperature || 0.7;
  document.getElementById('tempVal').textContent = cfg.temperature || 0.7;
  document.getElementById('maxTokens').value = cfg.max_tokens || 8192;
  document.getElementById('defaultShell').value = cfg.default_shell || '/bin/bash';
  document.getElementById('workspaceDir').value = cfg.workspace_dir || '~/KaliMind';
  document.getElementById('streamToggle').checked = cfg.streaming !== false;
  document.getElementById('sandboxToggle').checked = cfg.sandbox_risky_commands !== false;
  document.getElementById('confirmToggle').checked = cfg.require_confirmation !== false;
  document.getElementById('auditToggle').checked = cfg.audit_logging !== false;

  if (cfg.gemini_model) {
    document.getElementById('activeModel').textContent = cfg.gemini_model;
  }

  updateApiStatus(keyInput.placeholder !== 'Enter your Gemini API key');
}

async function saveSettings() {
  const key = document.getElementById('apiKey').value;
  const data = {
    temperature: parseFloat(document.getElementById('temperature').value),
    max_tokens: parseInt(document.getElementById('maxTokens').value),
    default_shell: document.getElementById('defaultShell').value,
    workspace_dir: document.getElementById('workspaceDir').value,
    streaming: document.getElementById('streamToggle').checked,
    sandbox_risky_commands: document.getElementById('sandboxToggle').checked,
    require_confirmation: document.getElementById('confirmToggle').checked,
    audit_logging: document.getElementById('auditToggle').checked,
  };

  let hasNewKey = false;
  if (key) {
    data.gemini_api_key = key;
    hasNewKey = true;
  }

  const res = await api('POST', '/config', data);
  if (res.status !== 'ok') {
    alert('Failed to save settings');
    return;
  }

  const verifyKey = key || (document.getElementById('apiKey').placeholder === 'API key is set' ? null : '');
  if (verifyKey !== null) {
    const vres = await api('POST', '/config/verify-key', { key: key || undefined });
    if (vres.valid) {
      const bestModel = vres.models?.find(m => m.includes('gemini-2.0-flash')) || vres.models?.[0] || 'gemini-2.0-flash';
      await api('POST', '/config', { gemini_model: bestModel });
      document.getElementById('activeModel').textContent = bestModel;
      updateApiStatus(true);
      alert('API key is valid and working! Settings saved.');
    } else {
      updateApiStatus(false);
      alert('API key is NOT working: ' + (vres.error || 'Unknown error'));
    }
  } else {
    alert('Settings saved successfully!');
  }

  loadSettings();
}

function toggleApiKeyVisibility() {
  const input = document.getElementById('apiKey');
  input.type = input.type === 'password' ? 'text' : 'password';
}

function updateApiStatus(online) {
  const el = document.getElementById('apiStatus');
  el.innerHTML = `<span class="status-dot ${online ? 'online' : 'offline'}"></span>${online ? 'API Key Set' : 'No API Key'}`;
}

// ─── Modal ─────────────────────────────────────────────────────

function showModal(title, body) {
  document.getElementById('modalTitle').textContent = title;
  document.getElementById('modalBody').innerHTML = body;
  document.getElementById('modal').classList.remove('hidden');
}

function closeModal() {
  document.getElementById('modal').classList.add('hidden');
}

// ─── Helpers ───────────────────────────────────────────────────

function formatBytes(bytes) {
  if (!bytes || bytes === 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  const i = Math.floor(Math.log(bytes) / Math.log(1024));
  return `${(bytes / Math.pow(1024, i)).toFixed(1)} ${units[i]}`;
}

function escapeHtml(str) {
  if (!str) return '';
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

function showStatus(msg) {
  const el = document.createElement('div');
  el.style.cssText = 'position:fixed;bottom:20px;right:20px;background:var(--success);color:#000;padding:10px 20px;border-radius:8px;font-weight:600;z-index:200;animation:fadeIn 0.2s';
  el.textContent = msg;
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 2000);
}

// ─── Init ──────────────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
  loadSettings();
  refreshDashboard();
  newTerminal();
  setInterval(refreshDashboard, 5000);

  document.getElementById('chatInput').addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(); }
  });

  document.addEventListener('click', (e) => {
    if (e.target.classList.contains('modal')) closeModal();
  });
});
