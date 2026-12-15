import os, re, shlex, sqlite3, zipfile, subprocess, signal, shutil, psutil, time, datetime, warnings
from flask import Flask, render_template_string, request, redirect, url_for, session, jsonify, send_file
from werkzeug.utils import secure_filename
from flask_socketio import SocketIO

warnings.filterwarnings("ignore", category=DeprecationWarning)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
running_procs = {}
start_times = {}

SIGNUP_LOCK_MSG = "अभी रजिस्टर बंद है — यह RDX KING (Owner) की तरफ से लॉक किया गया है।"
LOGIN_LOCK_MSG = "अभी लॉगिन बंद है — यह RDX KING (Owner) की तरफ से लॉक किया गया है।"

BLOCKED_CMD_PATTERNS = [
    r"(^|\s)(cat|head|tail|less|more|nl|tac|base64|xxd|od|strings|cp|mv|rm|chmod|chown|ln|tar|zip|unzip|curl|wget|nc|ncat|socat|ssh|scp|sftp|perl|php|ruby|node|env|printenv|export|set|id|whoami|uname|ps|kill|pkill|killall|mount|umount|dd|mkfs|fdisk|iptables|ufw)(\s|$)",
    r"\.\./",
    r"/app(/|$)",
    r"nehost\.db",
    r"/etc/",
    r"/proc/",
    r"/root/",
    r"/var/",
    r"[;&|`$><]",
]

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=0">
  <title>RDX KING HOST</title>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&display=swap');
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: 'Plus Jakarta Sans', sans-serif;
      background: #050505;
      color: #ffffff;
      min-height: 100vh;
      display: flex;
      justify-content: center;
      align-items: center;
      padding: 24px;
      text-align: center;
    }
    .card {
      max-width: 540px;
      width: 100%;
      background: rgba(20, 22, 29, 0.88);
      border: 1px solid rgba(255, 255, 255, 0.09);
      border-radius: 26px;
      padding: 36px 24px;
    }
    h1 { margin: 0 0 10px; font-size: 30px; font-weight: 800; }
    p { margin: 0 0 24px; color: #9ea3ae; font-size: 14px; line-height: 1.6; }
    .btns { display: flex; flex-wrap: wrap; gap: 12px; justify-content: center; }
    .btn {
      padding: 13px 22px;
      border-radius: 14px;
      font-weight: 700;
      font-size: 14px;
      text-decoration: none;
      color: #fff;
      background: rgba(255, 255, 255, 0.08);
      border: 1px solid rgba(255, 255, 255, 0.1);
    }
    .btn-primary { background: #007aff; border-color: transparent; }
  </style>
</head>
<body>
  <div class="card">
    <h1>RDX KING HOST</h1>
    <p>Cloud & Bot Hosting Platform</p>
    <div class="btns">
      <a href="/login" class="btn btn-primary">Login</a>
      <a href="/signup" class="btn">Create Account</a>
    </div>
  </div>
</body>
</html>
"""

LOGIN_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1, user-scalable=0">
    <title>RDX KING HOST | Login</title>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
    <script src="https://cdn.jsdelivr.net/npm/sweetalert2@11"></script>
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
        :root {
            --accent: #007aff; --bg: #000000; --card-bg: rgba(28, 28, 30, 0.72);
            --border: rgba(255, 255, 255, 0.12); --input-bg: rgba(255, 255, 255, 0.06);
            --text-secondary: #8e8e93;
        }
        * { box-sizing: border-box; }
        body {
            background-color: var(--bg); min-height: 100dvh; display: flex; justify-content: center;
            align-items: center; color: #fff; font-family: 'Plus Jakarta Sans', sans-serif; margin: 0; padding: 20px;
        }
        .login-card {
            width: 100%; max-width: 420px; background: var(--card-bg);
            border: 1px solid var(--border); border-radius: 28px; padding: 34px 26px; text-align: center;
        }
        h2 { font-size: 26px; font-weight: 800; margin: 0 0 6px; }
        .subtitle { color: var(--text-secondary); font-size: 13px; margin-bottom: 24px; }
        .input-wrapper { position: relative; margin-bottom: 16px; }
        .input-wrapper input {
            width: 100%; padding: 15px 16px; background: var(--input-bg);
            border: 1px solid var(--border); border-radius: 15px; color: #fff; font-size: 15px; outline: none;
        }
        .btn-submit {
            width: 100%; padding: 15px; background: var(--accent); border: none; border-radius: 15px;
            color: #fff; font-size: 15px; font-weight: 700; cursor: pointer; margin-top: 6px;
        }
        .lock-status-red {
            margin-top: 12px; text-align: center; color: #ff3b30; font-size: 13px; font-weight: 800; line-height: 1.45;
        }
        .footer-link { margin-top: 20px; font-size: 13px; color: var(--text-secondary); }
        .footer-link a { color: var(--accent); text-decoration: none; font-weight: 700; }
    </style>
</head>
<body>
    <div class="login-card">
        <h2>RDX KING HOST</h2>
        <p class="subtitle">Sign in to your account</p>
        <form id="authForm" onsubmit="handleAuth(event)">
            <div class="input-wrapper">
                <input type="email" name="email" placeholder="Email Address" required autocomplete="email">
            </div>
            <div class="input-wrapper">
                <input type="password" name="password" placeholder="Password" required>
            </div>
            <button type="submit" class="btn-submit" id="submitBtn">Login</button>
            <div id="lockMsg" class="lock-status-red"></div>
        </form>
        <div class="footer-link">
            New here? <a href="/signup">Create an account</a>
        </div>
    </div>
    <script>
        const IS_MAINTENANCE = {{ 'true' if maintenance_mode else 'false' }};
        const DEFAULT_LOCK_MSG = {{ (lock_msg or 'अभी लॉगिन बंद है — यह RDX KING (Owner) की तरफ से लॉक किया गया है।') | tojson }};

        function showRedLockMessage(text) {
            document.getElementById('lockMsg').textContent = text || DEFAULT_LOCK_MSG;
        }

        async function handleAuth(e) {
            e.preventDefault();
            if (IS_MAINTENANCE) {
                showRedLockMessage(DEFAULT_LOCK_MSG);
                return;
            }
            const btn = document.getElementById('submitBtn');
            btn.disabled = true;
            btn.innerText = 'Verifying...';
            try {
                const formData = new FormData(e.target);
                const response = await fetch('/login', { method: 'POST', body: formData });
                const data = await response.json();
                if (response.status === 503 || data.status === 'locked') {
                    showRedLockMessage(data.msg || DEFAULT_LOCK_MSG);
                    btn.disabled = false;
                    btn.innerText = 'Login';
                } else if (response.status === 200) {
                    window.location.href = data.url;
                } else {
                    Swal.fire({ icon: 'warning', title: 'Login Failed', text: data.msg || 'Invalid credentials', background: '#1c1c1e', color: '#fff' });
                    btn.disabled = false;
                    btn.innerText = 'Login';
                }
            } catch (err) {
                btn.disabled = false;
                btn.innerText = 'Login';
            }
        }
    </script>
</body>
</html>
"""

SIGNUP_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=0">
  <title>RDX KING HOST | Create Account</title>
  <script src="https://cdn.jsdelivr.net/npm/sweetalert2@11"></script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;800&display=swap');
    :root {
      --bg: #050505; --card: rgba(18, 18, 22, 0.85); --accent: #007aff;
      --border: rgba(255, 255, 255, 0.09); --text-main: #ffffff; --text-dim: #a1a1aa;
    }
    * { box-sizing: border-box; outline: none; }
    body {
      margin: 0; font-family: 'Plus Jakarta Sans', sans-serif; background: var(--bg); color: var(--text-main);
      min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 20px;
    }
    .signup-box {
      background: var(--card); padding: 28px; border-radius: 24px;
      border: 1px solid var(--border); width: 100%; max-width: 450px;
    }
    h2 { margin: 0 0 4px; font-weight: 800; text-align: center; }
    p { color: var(--text-dim); font-size: 13px; margin: 0 0 20px; text-align: center; }
    .form-group { margin-bottom: 13px; }
    .form-group label { display: block; font-size: 11px; font-weight: 700; color: var(--text-dim); margin-bottom: 5px; text-transform: uppercase; }
    .input-row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    input[type="text"], input[type="email"], input[type="password"] {
      width: 100%; padding: 12px 14px; background: rgba(255,255,255,0.05); border: 1px solid var(--border);
      border-radius: 12px; color: #fff; font-size: 14px;
    }
    .btn-signup {
      width: 100%; padding: 14px; background: var(--accent); color: #fff; border: none; border-radius: 12px;
      font-weight: 800; font-size: 14px; margin-top: 8px; cursor: pointer;
    }
    .lock-status-red {
      margin-top: 12px; text-align: center; color: #ff3b30; font-size: 13px; font-weight: 800; line-height: 1.45;
    }
    .footer-text { text-align: center; margin-top: 18px; font-size: 13px; color: var(--text-dim); }
    .footer-text a { color: var(--accent); text-decoration: none; font-weight: 700; }
  </style>
</head>
<body>
<div class="signup-box">
  <h2>Create Account</h2>
  <p>RDX KING HOST</p>
  <form id="signupForm" enctype="multipart/form-data">
    <div class="input-row">
      <div class="form-group">
        <label>First Name</label>
        <input type="text" name="fname" required>
      </div>
      <div class="form-group">
        <label>Last Name</label>
        <input type="text" name="lname" required>
      </div>
    </div>
    <div class="form-group">
      <label>Username</label>
      <input type="text" name="username" required>
    </div>
    <div class="form-group">
      <label>Email Address</label>
      <input type="email" name="email" required>
    </div>
    <div class="input-row">
      <div class="form-group">
        <label>Password</label>
        <input type="password" name="password" required>
      </div>
      <div class="form-group">
        <label>Confirm</label>
        <input type="password" name="confirm_password" required>
      </div>
    </div>
    <button type="submit" class="btn-signup" id="signupBtn">REGISTER NOW</button>
    <div id="lockMsg" class="lock-status-red"></div>
  </form>
  <div class="footer-text">
    Already have an account? <a href="/login">Login</a>
  </div>
</div>
<script>
const IS_MAINTENANCE = {{ 'true' if maintenance_mode else 'false' }};
const DEFAULT_LOCK_MSG = {{ (lock_msg or 'अभी रजिस्टर बंद है — यह RDX KING (Owner) की तरफ से लॉक किया गया है।') | tojson }};

function showRedLockMessage(text) {
  document.getElementById('lockMsg').textContent = text || DEFAULT_LOCK_MSG;
}

document.getElementById('signupForm').onsubmit = async (e) => {
  e.preventDefault();
  if (IS_MAINTENANCE) {
    showRedLockMessage(DEFAULT_LOCK_MSG);
    return;
  }
  const formData = new FormData(e.target);
  const btn = document.getElementById('signupBtn');
  btn.disabled = true;
  try {
    const res = await fetch('/signup', { method: 'POST', body: formData });
    const result = await res.json();
    if (res.status === 503 || result.status === 'locked') {
      showRedLockMessage(result.msg || DEFAULT_LOCK_MSG);
      btn.disabled = false;
      return;
    }
    if (result.status === 'success') {
      window.location.href = result.url;
    } else {
      Swal.fire({ title: 'Error', text: result.msg, icon: 'error', background: '#1c1c1e', color: '#fff' });
      btn.disabled = false;
    }
  } catch (err) {
    btn.disabled = false;
  }
};
</script>
</body>
</html>
"""

DASHBOARD_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=0">
  <title>RDX KING HOST | Dashboard</title>
  <script src="https://cdn.jsdelivr.net/npm/sweetalert2@11"></script>
  <style>
    body { margin:0; font-family:sans-serif; background:#050505; color:#fff; padding:20px; }
    .btn { background:#007aff; color:#fff; border:none; border-radius:10px; padding:9px 13px; font-weight:700; cursor:pointer; text-decoration:none; display:inline-block; }
    .btn-danger { background:#ff453a; }
    .box { background:#14161d; border:1px solid rgba(255,255,255,0.09); border-radius:16px; padding:16px; margin-bottom:16px; }
    pre { background:#07080b; padding:12px; border-radius:10px; overflow:auto; max-height:300px; font-size:12px; }
    input, textarea { width:100%; padding:10px; border-radius:10px; border:1px solid rgba(255,255,255,0.1); background:rgba(255,255,255,0.05); color:#fff; margin-bottom:10px; box-sizing:border-box; }
  </style>
</head>
<body>
  <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:16px;">
    <strong>RDX KING HOST</strong>
    <div>
      <button class="btn" onclick="createServer()">New Server</button>
      <a href="/logout" class="btn btn-danger">Logout</a>
    </div>
  </div>
  <div id="serversList"></div>
  <div id="workspace" class="box" style="display:none;">
    <h3 id="srvTitle"></h3>
    <div style="margin-bottom:10px;">
      <button class="btn" onclick="srvAction('start')">Start</button>
      <button class="btn" onclick="srvAction('restart')">Restart</button>
      <button class="btn btn-danger" onclick="srvAction('stop')">Stop</button>
      <button class="btn btn-danger" onclick="deleteCurrentServer()">Delete</button>
    </div>
    <pre id="consoleOut"></pre>
    <input id="cmdInput" placeholder="pip install flask / ls / pwd">
    <button class="btn" onclick="runCmd()">Run</button>
    <hr style="border-color:rgba(255,255,255,0.08); margin:16px 0;">
    <input id="newFileName" placeholder="main.py">
    <button class="btn" onclick="makeFile()">Create File</button>
    <div id="filesList" style="margin:10px 0;"></div>
    <input id="editingFile" placeholder="Filename">
    <textarea id="fileEditor" rows="6"></textarea>
    <button class="btn" onclick="saveFileContent()">Save File</button>
  </div>
  <script>
    let currentFolder = '';
    async function loadServers() {
      const res = await fetch('/servers');
      const data = await res.json();
      document.getElementById('serversList').innerHTML = (data.servers || []).map(s => `
        <div class="box">
          <strong>${s.name}</strong> (${s.online ? 'Online' : 'Offline'})
          <div style="margin-top:8px;">
            <button class="btn" onclick="selectServer('${s.folder}', '${s.name}')">Manage</button>
            <button class="btn btn-danger" onclick="deleteServerByFolder('${s.folder}')">Delete</button>
          </div>
        </div>
      `).join('');
    }
    async function createServer() {
      const { value: name } = await Swal.fire({ title: 'Server Name', input: 'text', background:'#1c1c1e', color:'#fff', showCancelButton:true });
      if (!name) return;
      const res = await fetch('/add', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({name}) });
      const data = await res.json();
      if (data.status === 'success') loadServers();
      else Swal.fire({ icon:'error', title:data.msg || 'Error', background:'#1c1c1e', color:'#fff' });
    }
    async function deleteServerByFolder(folder) {
      await fetch(`/server/delete/${folder}`, { method:'POST' });
      if (currentFolder === folder) { currentFolder = ''; document.getElementById('workspace').style.display = 'none'; }
      loadServers();
    }
    async function deleteCurrentServer() { if (currentFolder) await deleteServerByFolder(currentFolder); }
    function selectServer(folder, name) {
      currentFolder = folder;
      document.getElementById('workspace').style.display = 'block';
      document.getElementById('srvTitle').textContent = name;
      refreshLogAndFiles();
    }
    async function refreshLogAndFiles() {
      if (!currentFolder) return;
      const l = await (await fetch(`/server/log/${currentFolder}`)).json();
      document.getElementById('consoleOut').textContent = l.log || '';
      const files = await (await fetch(`/files/list/${currentFolder}?path=`)).json();
      document.getElementById('filesList').innerHTML = files.map(f => f.is_dir ? '' : `<button class="btn" style="margin-right:6px;" onclick="openFile('${f.name}')">${f.name}</button>`).join('');
    }
    async function srvAction(act) { await fetch(`/server/action/${currentFolder}/${act}`, { method:'POST' }); refreshLogAndFiles(); }
    async function runCmd() {
      const cmd = document.getElementById('cmdInput').value.trim();
      if (!cmd) return;
      await fetch(`/server/command/${currentFolder}`, { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({command:cmd}) });
      document.getElementById('cmdInput').value = '';
      setTimeout(refreshLogAndFiles, 500);
    }
    async function makeFile() {
      const name = document.getElementById('newFileName').value.trim();
      if (!name) return;
      await fetch(`/files/create-file/${currentFolder}`, { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({name, path:''}) });
      document.getElementById('newFileName').value = '';
      refreshLogAndFiles();
    }
    async function openFile(name) {
      const d = await (await fetch(`/files/read/${currentFolder}?name=${encodeURIComponent(name)}&path=`)).json();
      document.getElementById('editingFile').value = name;
      document.getElementById('fileEditor').value = d.content || '';
    }
    async function saveFileContent() {
      const name = document.getElementById('editingFile').value.trim();
      const content = document.getElementById('fileEditor').value;
      if (!name) return;
      await fetch(`/files/save/${currentFolder}`, { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({name, path:'', content}) });
      refreshLogAndFiles();
    }
    loadServers();
  </script>
</body>
</html>
"""

ADMIN_LOGIN_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=0">
  <title>Admin Login</title>
  <style>
    body { margin:0; font-family:sans-serif; background:#050505; color:#fff; min-height:100vh; display:flex; align-items:center; justify-content:center; padding:20px; }
    .card { width:100%; max-width:380px; background:#14161d; padding:28px; border-radius:20px; text-align:center; }
    input { width:100%; padding:12px; border-radius:12px; border:1px solid rgba(255,255,255,0.1); background:rgba(255,255,255,0.05); color:#fff; margin-bottom:12px; box-sizing:border-box; }
    button { width:100%; padding:12px; border-radius:12px; border:none; background:#007aff; color:#fff; font-weight:700; cursor:pointer; }
  </style>
</head>
<body>
  <div class="card">
    <h3>Admin Login</h3>
    <form method="POST" action="/admin-login">
      <input type="text" name="username" placeholder="Username" required>
      <input type="password" name="password" placeholder="Password" required>
      <button type="submit">Login</button>
    </form>
  </div>
</body>
</html>
"""

ADMIN_PANEL_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=0">
  <title>Admin Panel</title>
  <script src="https://cdn.jsdelivr.net/npm/sweetalert2@11"></script>
  <style>
    body { margin:0; font-family:sans-serif; background:#050505; color:#fff; padding:20px; }
    .btn { background:#007aff; color:#fff; border:none; border-radius:10px; padding:9px 13px; font-weight:700; cursor:pointer; text-decoration:none; display:inline-block; }
    .btn-danger { background:#ff453a; }
    .btn-success { background:#30d158; color:#000; }
    .box { background:#14161d; border:1px solid rgba(255,255,255,0.09); border-radius:16px; padding:16px; margin-bottom:16px; }
    input { width:100%; padding:10px; border-radius:10px; border:1px solid rgba(255,255,255,0.1); background:rgba(255,255,255,0.05); color:#fff; margin-bottom:10px; box-sizing:border-box; }
    table { width:100%; border-collapse:collapse; }
    th, td { padding:10px; border-bottom:1px solid rgba(255,255,255,0.08); text-align:left; font-size:13px; }
  </style>
</head>
<body>
  <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:16px; flex-wrap:wrap; gap:10px;">
    <strong>RDX KING ADMIN</strong>
    <div>
      <button id="maintToggleBtn" class="btn btn-danger" onclick="toggleMaintenance()">Maintenance: OFF</button>
      <a href="/logout" class="btn">Logout</a>
    </div>
  </div>
  <div class="box">
    <h3>Update Limit By Gmail</h3>
    <input type="email" id="limitEmail" placeholder="user@example.com">
    <input type="number" id="limitValue" placeholder="Server limit">
    <button class="btn" onclick="updateLimitByGmail()">Update Limit</button>
  </div>
  <div class="box">
    <h3>All Servers</h3>
    <div style="overflow:auto;"><table><thead><tr><th>Server</th><th>Owner</th><th>Email / Pass</th><th>Action</th></tr></thead><tbody id="serversTbody"></tbody></table></div>
  </div>
  <div class="box">
    <h3>Users</h3>
    <div style="overflow:auto;"><table><thead><tr><th>ID</th><th>User</th><th>Email</th><th>Limit</th><th>Action</th></tr></thead><tbody id="usersTbody"></tbody></table></div>
  </div>
  <div class="box">
    <h3>Change Admin Credentials</h3>
    <input type="text" id="newAdminUser" placeholder="New username">
    <input type="password" id="newAdminPass" placeholder="New password">
    <button class="btn" onclick="changeAdminCreds()">Save</button>
  </div>
  <script>
    let maintenanceEnabled = false;
    function renderMaintBtn() {
      const btn = document.getElementById('maintToggleBtn');
      btn.className = maintenanceEnabled ? 'btn btn-success' : 'btn btn-danger';
      btn.textContent = maintenanceEnabled ? 'Maintenance: ON' : 'Maintenance: OFF';
    }
    async function toggleMaintenance() {
      const res = await fetch('/admin/maintenance', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({enabled:!maintenanceEnabled}) });
      const d = await res.json();
      if (d.status === 'success') { maintenanceEnabled = !!d.maintenance_mode; renderMaintBtn(); }
    }
    async function loadStats() {
      const res = await fetch('/admin/stats');
      if (!res.ok) return;
      const d = await res.json();
      maintenanceEnabled = !!d.maintenance_mode;
      renderMaintBtn();
      document.getElementById('usersTbody').innerHTML = (d.users || []).map(u => `
        <tr><td>#${u.id}</td><td>${u.fname || ''} ${u.username || ''}</td><td>${u.email || ''}</td><td>${u.server_limit}</td>
        <td><button class="btn btn-danger" onclick="deleteUser(${u.id})">Delete</button></td></tr>
      `).join('');
    }
    async function loadServers() {
      const res = await fetch('/admin/all-servers');
      if (!res.ok) return;
      const d = await res.json();
      document.getElementById('serversTbody').innerHTML = (d.servers || []).map(s => `
        <tr><td>${s.name}</td><td>${s.owner_name}</td><td>${s.email} / ${s.password}</td>
        <td><button class="btn btn-danger" onclick="deleteServer(${s.server_id})">Delete</button></td></tr>
      `).join('');
    }
    async function updateLimitByGmail() {
      const email = document.getElementById('limitEmail').value.trim();
      const limit = document.getElementById('limitValue').value;
      const d = await (await fetch('/admin/user/update', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({email, limit}) })).json();
      Swal.fire({ icon: d.status === 'success' ? 'success' : 'error', title: d.msg || 'Done', background:'#1c1c1e', color:'#fff' });
      loadStats();
    }
    async function changeAdminCreds() {
      const username = document.getElementById('newAdminUser').value.trim();
      const password = document.getElementById('newAdminPass').value;
      const d = await (await fetch('/admin/change-credentials', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({username, password}) })).json();
      Swal.fire({ icon: d.status === 'success' ? 'success' : 'error', title: d.msg || 'Done', background:'#1c1c1e', color:'#fff' });
    }
    async function deleteServer(sid) { await fetch(`/admin/delete-server/${sid}`, { method:'POST' }); loadServers(); loadStats(); }
    async function deleteUser(uid) { await fetch(`/admin/delete-user/${uid}`, { method:'POST' }); loadStats(); loadServers(); }
    loadStats(); loadServers();
  </script>
</body>
</html>
"""

TEMPLATES_MAP = {
    "index.html": INDEX_HTML,
    "web/login.html": LOGIN_HTML,
    "web/signup.html": SIGNUP_HTML,
    "web/dashboard.html": DASHBOARD_HTML,
    "web/admin_login.html": ADMIN_LOGIN_HTML,
    "web/admin_panel.html": ADMIN_PANEL_HTML,
}

socketio = SocketIO(cors_allowed_origins="*", async_mode="threading")


def get_db():
    db_path = os.path.join(BASE_DIR, "storage", "nehost.db")
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs(os.path.join(BASE_DIR, "storage"), exist_ok=True)
    db = get_db()
    db.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        fname TEXT, lname TEXT, username TEXT, email TEXT, password TEXT,
        pfp TEXT DEFAULT 'default.png',
        role TEXT DEFAULT 'free',
        status TEXT DEFAULT 'active',
        server_limit INTEGER DEFAULT 1,
        notifications TEXT DEFAULT ''
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS servers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER, name TEXT, folder TEXT,
        status TEXT, startup TEXT, pid INTEGER,
        server_status TEXT DEFAULT 'active'
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER, subject TEXT, message TEXT,
        status TEXT DEFAULT 'open', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS admin_settings (
        id INTEGER PRIMARY KEY,
        username TEXT, password TEXT,
        maintenance_mode INTEGER DEFAULT 0
    )""")
    cols = [c["name"] for c in db.execute("PRAGMA table_info(admin_settings)").fetchall()]
    if "maintenance_mode" not in cols:
        db.execute("ALTER TABLE admin_settings ADD COLUMN maintenance_mode INTEGER DEFAULT 0")
    if not db.execute("SELECT * FROM admin_settings WHERE id=1").fetchone():
        db.execute('INSERT INTO admin_settings (id, username, password, maintenance_mode) VALUES (1, "neverexits", "1100", 0)')
    db.commit()
    db.close()


def is_safe_path(base_root, target_path):
    real_root = os.path.realpath(base_root)
    real_target = os.path.realpath(target_path)
    return real_target == real_root or real_target.startswith(real_root + os.sep)


def is_blocked_command(cmd):
    low = cmd.strip().lower()
    if not low:
        return True
    for pat in BLOCKED_CMD_PATTERNS:
        if re.search(pat, low):
            return True
    return False


def create_app():
    app = Flask(__name__, static_folder=os.path.join(BASE_DIR, "static"))
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "rdx_king_host_secure_key_9921")
    app.config["BASE_STORAGE"] = os.path.join(BASE_DIR, "storage", "instances")
    app.config["UPLOAD_FOLDER"] = os.path.join(BASE_DIR, "static", "uploads")
    app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024

    os.makedirs(app.config["BASE_STORAGE"], exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    init_db()
    socketio.init_app(app)

    def render_page(template_name, **ctx):
        html_src = TEMPLATES_MAP.get(template_name) or TEMPLATES_MAP.get(os.path.basename(template_name)) or INDEX_HTML
        return render_template_string(html_src, **ctx)

    def can_access_folder(folder):
        if session.get("admin_logged"):
            return True
        uid = session.get("user_id")
        if not uid:
            return False
        db = get_db()
        row = db.execute("SELECT id FROM servers WHERE folder=? AND user_id=?", (folder, uid)).fetchone()
        db.close()
        return bool(row)

    def get_precise_uptime(start_timestamp):
        if not start_timestamp:
            return "Offline"
        diff = int(time.time() - start_timestamp)
        months, rem = divmod(diff, 2592000)
        days, rem = divmod(rem, 84600)
        hours, rem = divmod(rem, 3600)
        minutes, _ = divmod(rem, 60)
        parts = []
        if months > 0:
            parts.append(f"{months}mo")
        if days > 0:
            parts.append(f"{days}d")
        if hours > 0:
            parts.append(f"{hours}h")
        parts.append(f"{minutes}m")
        return " ".join(parts)

    def is_server_online(folder, saved_pid):
        if folder in running_procs and running_procs[folder].poll() is None:
            return True
        if saved_pid and psutil.pid_exists(saved_pid):
            try:
                p = psutil.Process(saved_pid)
                if p.is_running() and p.status() != psutil.STATUS_ZOMBIE:
                    return True
            except Exception:
                pass
        return False

    def is_maintenance_on():
        db = get_db()
        row = db.execute("SELECT maintenance_mode FROM admin_settings WHERE id=1").fetchone()
        db.close()
        return bool(row and row["maintenance_mode"] == 1)

    @app.route("/")
    def home():
        return render_page("index.html"), 200

    @app.route("/signup", methods=["GET", "POST"])
    def signup():
        maint = is_maintenance_on() and not session.get("admin_logged")
        if request.method == "POST":
            if maint:
                return jsonify({"status": "locked", "msg": SIGNUP_LOCK_MSG}), 503
            fname = (request.form.get("fname") or "").strip()
            lname = (request.form.get("lname") or "").strip()
            username = (request.form.get("username") or "").strip()
            email = (request.form.get("email") or "").strip().lower()
            pwd = request.form.get("password") or ""
            cpwd = request.form.get("confirm_password") or ""
            if pwd != cpwd:
                return jsonify({"status": "error", "msg": "Passwords do not match!"}), 400
            db = get_db()
            existing_user = db.execute(
                "SELECT id FROM users WHERE LOWER(email)=? OR LOWER(username)=?",
                (email, username.lower()),
            ).fetchone()
            if existing_user:
                db.close()
                return jsonify({"status": "error", "msg": "Email or Username already taken!"}), 400
            db.execute(
                "INSERT INTO users (fname, lname, username, email, password, server_limit, role, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (fname, lname, username, email, pwd, 1, "free", "active"),
            )
            db.commit()
            db.close()
            return jsonify({"status": "success", "url": url_for("login")})
        return render_page("web/signup.html", maintenance_mode=maint, lock_msg=SIGNUP_LOCK_MSG)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        maint = is_maintenance_on() and not session.get("admin_logged")
        if request.method == "POST":
            if maint:
                return jsonify({"status": "locked", "msg": LOGIN_LOCK_MSG}), 503
            identifier = (request.form.get("email") or request.form.get("username") or "").strip().lower()
            pwd = request.form.get("password") or ""
            db = get_db()
            user = db.execute(
                "SELECT * FROM users WHERE (LOWER(email)=? OR LOWER(username)=?) AND password=?",
                (identifier, identifier, pwd),
            ).fetchone()
            db.close()
            if user:
                if user["status"] == "banned":
                    return jsonify({"status": "banned", "msg": "Your account is suspended!"}), 403
                session["user_id"] = user["id"]
                return jsonify({"status": "success", "url": url_for("dashboard")}), 200
            return jsonify({"status": "error", "msg": "Invalid credentials!"}), 401
        return render_page("web/login.html", maintenance_mode=maint, lock_msg=LOGIN_LOCK_MSG)

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.route("/dashboard")
    def dashboard():
        if "user_id" not in session:
            return redirect(url_for("login"))
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
        db.close()
        if not user or user["status"] != "active":
            session.clear()
            return redirect(url_for("login"))
        return render_page("web/dashboard.html", user=user)

    @app.route("/admin-login", methods=["GET", "POST"])
    def admin_login():
        if request.method == "POST":
            user = (request.form.get("username") or "").strip()
            pwd = request.form.get("password") or ""
            db = get_db()
            admin = db.execute("SELECT * FROM admin_settings WHERE username=? AND password=?", (user, pwd)).fetchone()
            db.close()
            if admin:
                session["admin_logged"] = True
                return redirect(url_for("admin_panel"))
        return render_page("web/admin_login.html")

    @app.route("/admin/panel")
    def admin_panel():
        if not session.get("admin_logged"):
            return redirect(url_for("admin_login"))
        return render_page("web/admin_panel.html")

    @app.route("/admin/change-credentials", methods=["POST"])
    def admin_change_credentials():
        if not session.get("admin_logged"):
            return jsonify({"status": "error", "msg": "Unauthorized"}), 401
        d = request.json or {}
        new_user = (d.get("username") or "").strip()
        new_pass = d.get("password") or ""
        if not new_user or not new_pass:
            return jsonify({"status": "error", "msg": "Username aur Password dono zaroori hain!"}), 400
        db = get_db()
        db.execute("UPDATE admin_settings SET username=?, password=? WHERE id=1", (new_user, new_pass))
        db.commit()
        db.close()
        return jsonify({"status": "success", "msg": "RDX KING Admin username aur password update ho gaye!"})

    @app.route("/admin/stats")
    def admin_stats():
        if not session.get("admin_logged"):
            return jsonify({}), 401
        db = get_db()
        users = db.execute("SELECT * FROM users ORDER BY id DESC").fetchall()
        maint_row = db.execute("SELECT maintenance_mode FROM admin_settings WHERE id=1").fetchone()
        user_list = []
        for u in users:
            srvs = db.execute("SELECT * FROM servers WHERE user_id=?", (u["id"],)).fetchall()
            active_srvs = sum(1 for s in srvs if is_server_online(s["folder"], s["pid"]))
            user_list.append({
                "id": u["id"], "fname": u["fname"], "lname": u["lname"],
                "username": u["username"], "email": u["email"], "password": u["password"],
                "srv_count": len(srvs), "active_srvs": active_srvs, "server_limit": u["server_limit"],
            })
        db.close()
        return jsonify({"users": user_list, "maintenance_mode": bool(maint_row and maint_row["maintenance_mode"] == 1)})

    @app.route("/admin/all-servers")
    def admin_all_servers():
        if not session.get("admin_logged"):
            return jsonify({"servers": []}), 401
        db = get_db()
        rows = db.execute("""
            SELECT s.id AS server_id, s.name AS server_name, s.folder, s.pid,
                   u.fname, u.lname, u.username, u.email, u.password
            FROM servers s LEFT JOIN users u ON s.user_id = u.id ORDER BY s.id DESC
        """).fetchall()
        db.close()
        result = []
        for r in rows:
            owner_name = f"{r['fname'] or ''} {r['lname'] or ''}".strip() or "Unknown User"
            result.append({
                "server_id": r["server_id"], "name": r["server_name"], "folder": r["folder"],
                "online": is_server_online(r["folder"], r["pid"]),
                "owner_name": owner_name, "username": r["username"] or "-",
                "email": r["email"] or "-", "password": r["password"] or "-",
            })
        return jsonify({"servers": result})

    @app.route("/admin/user/update", methods=["POST"])
    def update_user():
        if not session.get("admin_logged"):
            return jsonify({"status": "error"}), 401
        d = request.json or {}
        email = (d.get("email") or "").strip().lower()
        db = get_db()
        existing = db.execute("SELECT id, server_limit FROM users WHERE LOWER(email)=?", (email,)).fetchone()
        if not existing:
            db.close()
            return jsonify({"status": "error", "msg": "User not found!"}), 404
        new_limit = int(d["limit"]) if str(d.get("limit", "")).strip() != "" else existing["server_limit"]
        db.execute("UPDATE users SET server_limit=? WHERE id=?", (new_limit, existing["id"]))
        db.commit()
        db.close()
        return jsonify({"status": "success", "msg": f"Updated limit to {new_limit}"})

    @app.route("/admin/maintenance", methods=["POST"])
    def toggle_maintenance():
        if not session.get("admin_logged"):
            return jsonify({"status": "error"}), 401
        enabled = 1 if (request.json or {}).get("enabled") else 0
        db = get_db()
        db.execute("UPDATE admin_settings SET maintenance_mode=? WHERE id=1", (enabled,))
        db.commit()
        db.close()
        return jsonify({"status": "success", "maintenance_mode": bool(enabled)})

    @app.route("/admin/delete-server/<int:sid>", methods=["POST"])
    def admin_delete_server(sid):
        if not session.get("admin_logged"):
            return jsonify({"status": "error"}), 401
        db = get_db()
        srv = db.execute("SELECT folder FROM servers WHERE id=?", (sid,)).fetchone()
        if srv:
            folder = srv["folder"]
            if folder in running_procs:
                try:
                    os.killpg(os.getpgid(running_procs[folder].pid), signal.SIGKILL)
                except Exception:
                    pass
                del running_procs[folder]
            db.execute("DELETE FROM servers WHERE id=?", (sid,))
            db.commit()
            path = os.path.join(app.config["BASE_STORAGE"], folder)
            if is_safe_path(app.config["BASE_STORAGE"], path) and os.path.exists(path):
                shutil.rmtree(path)
        db.close()
        return jsonify({"status": "deleted"})

    @app.route("/admin/delete-user/<int:uid>", methods=["POST"])
    def delete_user(uid):
        if not session.get("admin_logged"):
            return jsonify({"status": "error"}), 401
        db = get_db()
        srvs = db.execute("SELECT folder FROM servers WHERE user_id=?", (uid,)).fetchall()
        for s in srvs:
            if s["folder"] in running_procs:
                try:
                    os.killpg(os.getpgid(running_procs[s["folder"]].pid), signal.SIGKILL)
                except Exception:
                    pass
                del running_procs[s["folder"]]
            path = os.path.join(app.config["BASE_STORAGE"], s["folder"])
            if is_safe_path(app.config["BASE_STORAGE"], path) and os.path.exists(path):
                shutil.rmtree(path)
        db.execute("DELETE FROM servers WHERE user_id=?", (uid,))
        db.execute("DELETE FROM users WHERE id=?", (uid,))
        db.commit()
        db.close()
        return jsonify({"status": "deleted"})

    @app.route("/files/list/<folder>")
    def flist(folder):
        if not can_access_folder(folder):
            return jsonify([]), 403
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        if not os.path.exists(inst_root):
            return jsonify([])
        return jsonify([{"name": f, "is_dir": os.path.isdir(os.path.join(inst_root, f))} for f in sorted(os.listdir(inst_root)) if f != "console.log"])

    @app.route("/files/read/<folder>")
    def fcontent(folder):
        if not can_access_folder(folder):
            return jsonify({"content": "Access Denied"}), 403
        file_name = request.args.get("name", "")
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        p = os.path.join(inst_root, file_name)
        if not is_safe_path(inst_root, p) or not os.path.isfile(p):
            return jsonify({"content": "Access Denied"}), 403
        with open(p, "r", encoding="utf-8", errors="ignore") as f:
            return jsonify({"content": f.read()})

    @app.route("/files/save/<folder>", methods=["POST"])
    def fsave(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        d = request.json or {}
        file_name = d.get("name", "")
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        p = os.path.join(inst_root, file_name)
        if not is_safe_path(inst_root, p) or os.path.basename(p) == "console.log":
            return jsonify({"status": "error"}), 403
        with open(p, "w", encoding="utf-8") as f:
            f.write(d.get("content", ""))
        return jsonify({"status": "saved"})

    @app.route("/files/create-file/<folder>", methods=["POST"])
    def create_file(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        clean_name = secure_filename((request.json or {}).get("name") or "")
        if not clean_name:
            return jsonify({"status": "error"}), 400
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        p = os.path.join(inst_root, clean_name)
        if not is_safe_path(inst_root, p):
            return jsonify({"status": "error"}), 403
        os.makedirs(inst_root, exist_ok=True)
        with open(p, "w") as f:
            f.write("")
        return jsonify({"status": "success"})

    @app.route("/server/command/<folder>", methods=["POST"])
    def server_command(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        cmd = ((request.json or {}).get("command") or "").strip()
        path = os.path.join(app.config["BASE_STORAGE"], folder)
        os.makedirs(path, exist_ok=True)
        log_file_path = os.path.join(path, "console.log")
        if is_blocked_command(cmd):
            return jsonify({"status": "blocked"})
        args = shlex.split(cmd)
        if not args or args[0] not in ("pip", "ls", "pwd", "echo", "python3"):
            return jsonify({"status": "blocked"})
        with open(log_file_path, "a") as f_log:
            f_log.write(f"\n$ {cmd}\n")
            f_log.flush()
            subprocess.Popen(args, cwd=path, stdout=f_log, stderr=f_log)
        return jsonify({"status": "ok"})

    @app.route("/server/action/<folder>/<act>", methods=["POST"])
    def server_action(folder, act):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        db = get_db()
        srv_data = db.execute("SELECT pid, startup FROM servers WHERE folder=?", (folder,)).fetchone()
        path = os.path.join(app.config["BASE_STORAGE"], folder)
        os.makedirs(path, exist_ok=True)
        log_file_path = os.path.join(path, "console.log")
        if act in ["start", "restart"]:
            if folder in running_procs:
                try:
                    os.killpg(os.getpgid(running_procs[folder].pid), signal.SIGKILL)
                except Exception:
                    pass
            startup_file = secure_filename(srv_data["startup"] if srv_data and srv_data["startup"] else "main.py") or "main.py"
            with open(log_file_path, "a") as f_log:
                f_log.write(f"\nInstance {act.upper()}ED\n")
                f_log.flush()
                proc = subprocess.Popen(["python3", startup_file], cwd=path, stdout=f_log, stderr=f_log, preexec_fn=os.setsid)
            running_procs[folder], start_times[folder] = proc, time.time()
            db.execute("UPDATE servers SET pid=? WHERE folder=?", (proc.pid, folder))
            db.commit()
        elif act == "stop":
            t_pid = running_procs[folder].pid if folder in running_procs else (srv_data["pid"] if srv_data else None)
            if t_pid:
                try:
                    os.killpg(os.getpgid(t_pid), signal.SIGKILL)
                except Exception:
                    pass
            if folder in running_procs:
                del running_procs[folder]
            db.execute("UPDATE servers SET pid=NULL WHERE folder=?", (folder,))
            db.commit()
        db.close()
        return jsonify({"status": "ok"})

    @app.route("/server/log/<folder>")
    def server_log(folder):
        if not can_access_folder(folder):
            return jsonify({"log": "Access denied", "online": False}), 403
        db = get_db()
        row = db.execute("SELECT pid FROM servers WHERE folder=?", (folder,)).fetchone()
        db.close()
        online = is_server_online(folder, row["pid"] if row else None)
        path = os.path.join(app.config["BASE_STORAGE"], folder, "console.log")
        log_text = ""
        if os.path.exists(path):
            with open(path, "r", errors="ignore") as f:
                log_text = f.read()[-5000:]
        return jsonify({"log": log_text, "online": online})

    @app.route("/server/delete/<folder>", methods=["POST"])
    def delete_server(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        db = get_db()
        if folder in running_procs:
            try:
                os.killpg(os.getpgid(running_procs[folder].pid), signal.SIGKILL)
            except Exception:
                pass
            del running_procs[folder]
        db.execute("DELETE FROM servers WHERE folder=?", (folder,))
        db.commit()
        db.close()
        path = os.path.join(app.config["BASE_STORAGE"], folder)
        if is_safe_path(app.config["BASE_STORAGE"], path) and os.path.exists(path):
            shutil.rmtree(path)
        return jsonify({"status": "deleted"})

    @app.route("/servers")
    def list_servers():
        if "user_id" not in session:
            return jsonify({"servers": [], "server_limit": 1})
        db = get_db()
        user = db.execute("SELECT server_limit FROM users WHERE id=?", (session["user_id"],)).fetchone()
        rows = db.execute("SELECT * FROM servers WHERE user_id=?", (session["user_id"],)).fetchall()
        db.close()
        srvs = [{"name": r["name"], "folder": r["folder"], "online": is_server_online(r["folder"], r["pid"])} for r in rows]
        return jsonify({"servers": srvs, "server_limit": user["server_limit"] if user else 1})

    @app.route("/add", methods=["POST"])
    def add_srv():
        if "user_id" not in session:
            return jsonify({"status": "error", "msg": "Please login first"}), 401
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
        count = db.execute("SELECT COUNT(*) as count FROM servers WHERE user_id=?", (session["user_id"],)).fetchone()["count"]
        if count >= user["server_limit"]:
            db.close()
            return jsonify({"status": "error", "msg": f"Limit Reached ({count}/{user['server_limit']})"}), 400
        name = (request.json or {}).get("name") or "server"
        folder = (secure_filename(name).lower() or "srv") + "_" + str(int(time.time()))
        db.execute("INSERT INTO servers (user_id, name, folder, status, startup) VALUES (?,?,?,?,?)", (session["user_id"], name, folder, "Offline", "main.py"))
        db.commit()
        db.close()
        os.makedirs(os.path.join(app.config["BASE_STORAGE"], folder), exist_ok=True)
        return jsonify({"status": "success"})

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 3000))
    socketio.run(app, host="0.0.0.0", port=port, allow_unsafe_werkzeug=True)
