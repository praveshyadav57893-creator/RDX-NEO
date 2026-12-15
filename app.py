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

INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1, user-scalable=0">
    <title>RDX KING HOST | Ultra Pro Max</title>

    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
    <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&display=swap">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/animate.css/4.1.1/animate.min.css"/>

    <script src="https://unpkg.com/scrollreveal"></script>

    <style>
        :root {
            --bg: #050505;
            --accent: #007aff;
            --accent-glow: rgba(0, 122, 255, 0.4);
            --glass: rgba(255, 255, 255, 0.03);
            --border: rgba(255, 255, 255, 0.1);
            --text-main: #ffffff;
            --text-sec: #a1a1a6;
        }

        * { margin: 0; padding: 0; box-sizing: border-box; font-family: 'Plus Jakarta Sans', sans-serif; scroll-behavior: smooth; }

        body {
            background-color: var(--bg);
            color: var(--text-main);
            overflow-x: hidden;
        }

        #matrix {
            position: fixed; top: 0; left: 0; width: 100%; height: 100%;
            z-index: -1; opacity: 0.15;
        }

        nav {
            display: flex; justify-content: space-between; align-items: center;
            padding: 15px 8%; background: rgba(5, 5, 5, 0.8);
            backdrop-filter: blur(20px); position: sticky; top: 0; z-index: 100;
            border-bottom: 0.5px solid var(--border);
        }

        .logo {
            font-size: 22px; font-weight: 800; letter-spacing: -1px;
            display: flex; align-items: center; gap: 10px;
        }
        .logo i { color: var(--accent); filter: drop-shadow(0 0 8px var(--accent-glow)); }

        .btn-login {
            background: var(--accent); color: white; padding: 8px 18px;
            border-radius: 10px; text-decoration: none; font-weight: 700; font-size: 13px;
            transition: 0.3s cubic-bezier(0.175, 0.885, 0.32, 1.275);
            box-shadow: 0 4px 15px var(--accent-glow);
            display: flex; align-items: center; gap: 6px;
        }
        .btn-login:active { transform: scale(0.9); }
        .btn-login:hover { transform: translateY(-2px); box-shadow: 0 6px 20px var(--accent-glow); }

        .hero { text-align: center; padding: 120px 5% 60px; }
        .hero h1 { font-size: clamp(35px, 8vw, 60px); margin-bottom: 20px; font-weight: 800; line-height: 1.1; }
        .hero span { color: var(--accent); text-shadow: 0 0 20px var(--accent-glow); }
        .hero p { color: var(--text-sec); font-size: 18px; max-width: 650px; margin: 0 auto 40px; }

        .main-btns { display: flex; gap: 15px; justify-content: center; flex-wrap: wrap; }

        .btn-main {
            padding: 15px 35px; border-radius: 15px; text-decoration: none; font-weight: 700;
            display: inline-flex; align-items: center; gap: 10px; transition: 0.4s;
            border: 1px solid var(--border); position: relative; overflow: hidden;
        }

        .btn-primary { background: var(--accent); color: white; border: none; box-shadow: 0 10px 25px var(--accent-glow); }
        .btn-secondary { background: var(--glass); color: white; backdrop-filter: blur(10px); }

        .btn-main:hover { transform: translateY(-5px); }
        .btn-main::after {
            content: ''; position: absolute; top: -50%; left: -50%; width: 200%; height: 200%;
            background: rgba(255,255,255,0.1); transform: rotate(45deg); transition: 0.5s;
        }
        .btn-main:active { transform: scale(0.95); }

        .features { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 25px; padding: 60px 8%; }
        .card {
            background: var(--glass); border: 1px solid var(--border);
            padding: 40px; border-radius: 28px; transition: 0.5s;
            text-align: left; overflow: hidden;
        }
        .card:hover {
            border-color: var(--accent); transform: translateY(-10px) scale(1.02);
            background: rgba(255,255,255,0.06);
            box-shadow: 0 20px 40px rgba(0,0,0,0.4);
        }
        .card i { font-size: 35px; color: var(--accent); margin-bottom: 25px; transition: 0.3s; }
        .card:hover i { transform: rotateY(360deg); }

        .contact {
            text-align: center; padding: 80px 8%;
            background: linear-gradient(180deg, transparent, var(--glass));
            margin: 40px 8%; border-radius: 35px; border: 1px solid var(--border);
        }

        footer { text-align: center; padding: 50px; color: var(--text-sec); font-size: 13px; border-top: 1px solid var(--border); }

        .reveal { visibility: hidden; }

        @media (max-width: 768px) {
            .hero h1 { font-size: 40px; }
            .btn-main { width: 100%; justify-content: center; }
        }
    </style>
</head>
<body>
    <canvas id="matrix"></canvas>

    <nav>
        <div class="logo animate__animated animate__fadeInLeft">
            <i class="fas fa-microchip"></i> RDX KING<span>PRO</span>
        </div>
        <div class="animate__animated animate__fadeInRight">
            <a href="/login" class="btn-login">Login <i class="fas fa-sign-in-alt"></i></a>
        </div>
    </nav>

    <div class="hero">
        <h1 class="reveal">Next Gen <span>Python Bot</span> Infrastructure</h1>
        <p class="reveal">Deploy, scale and manage your Telegram, Discord, and Python projects with elite-level security and speed.</p>
        <div class="main-btns reveal">
            <a href="/login" class="btn-main btn-primary">
                <i class="fas fa-rocket"></i> Launch Console
            </a>
            <a href="https://t.me/itzrdxking" class="btn-main btn-secondary" target="_blank">
                <i class="fab fa-telegram"></i> Admin Contact
            </a>
        </div>
    </div>

    <div class="features">
        <div class="card reveal">
            <i class="fab fa-python"></i>
            <h3>Python Optimized</h3>
            <p>Built specifically for Python bots with automatic dependency handling and instant crash recovery.</p>
        </div>
        <div class="card reveal">
            <i class="fas fa-bolt"></i>
            <h3>Turbo Resources</h3>
            <p>Experience the power of NVMe SSDs and dedicated RAM for lag-free execution of every bot command.</p>
        </div>
        <div class="card reveal">
            <i class="fas fa-shield-halved"></i>
            <h3>DDoS Protection</h3>
            <p>Layer 7 security shield ensures your bots remain reachable even during large-scale network floods.</p>
        </div>
    </div>

    <div class="contact reveal">
        <h2>Specialized Support?</h2>
        <p style="margin-bottom: 30px; color: var(--text-sec);">Our admins are online to help you with bot setup or custom server needs.</p>
        <a href="https://t.me/itzrdxking" class="btn-main btn-primary" target="_blank" style="padding: 12px 40px;">
            <i class="fab fa-telegram"></i> Message Admin
        </a>
    </div>

    <footer>
        &copy; 2026 RDX KING HOST | POWERED BY RDX KING ADVANCED SYSTEMS
    </footer>

    <script>
        const canvas = document.getElementById('matrix');
        const ctx = canvas.getContext('2d');
        canvas.width = window.innerWidth;
        canvas.height = window.innerHeight;
        const letters = "0101RDXKINGPROPYTHON";
        const fontSize = 16;
        const columns = canvas.width / fontSize;
        const drops = Array(Math.floor(columns)).fill(1);

        function drawMatrix() {
            ctx.fillStyle = 'rgba(0, 0, 0, 0.05)';
            ctx.fillRect(0, 0, canvas.width, canvas.height);
            ctx.fillStyle = '#007aff';
            ctx.font = fontSize + 'px monospace';
            for (let i = 0; i < drops.length; i++) {
                const text = letters.charAt(Math.floor(Math.random() * letters.length));
                ctx.fillText(text, i * fontSize, drops[i] * fontSize);
                if (drops[i] * fontSize > canvas.height && Math.random() > 0.975) drops[i] = 0;
                drops[i]++;
            }
        }
        setInterval(drawMatrix, 50);

        ScrollReveal().reveal('.reveal', {
            distance: '60px',
            duration: 1200,
            easing: 'cubic-bezier(0.5, 0, 0, 1)',
            interval: 200,
            origin: 'bottom',
            reset: false
        });

        document.querySelectorAll('.btn-main, .btn-login').forEach(btn => {
            btn.addEventListener('click', () => {
                if(window.navigator.vibrate) window.navigator.vibrate(15);
            });
        });
    </script>
</body>
</html>
"""

LOGIN_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1, user-scalable=0">
    <title>RDX KING HOST | Secure Access</title>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/animate.css/4.1.1/animate.min.css"/>
    <script src="https://cdn.jsdelivr.net/npm/sweetalert2@11"></script>
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
        :root {
            --accent: #007aff; --accent-glow: rgba(0, 122, 255, 0.4);
            --bg: #000000; --card-bg: rgba(28, 28, 30, 0.65);
            --border: rgba(255, 255, 255, 0.12); --input-bg: rgba(255, 255, 255, 0.06);
            --text-secondary: #8e8e93;
        }
        * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
        body {
            background-color: var(--bg); height: 100dvh; display: flex; justify-content: center;
            align-items: center; overflow: hidden; color: #fff; font-family: 'Plus Jakarta Sans', sans-serif; margin: 0;
        }
        .login-card {
            width: 92%; max-width: 420px; background: var(--card-bg); backdrop-filter: blur(28px);
            border: 1px solid var(--border); border-radius: 30px; padding: 36px 28px; text-align: center;
        }
        .brand-icon {
            width: 74px; height: 74px; background: linear-gradient(145deg, #1c1c1e, #2c2c2e);
            border-radius: 20px; margin: 0 auto 18px; display: flex; align-items: center; justify-content: center;
            font-size: 32px; color: var(--accent); border: 1px solid var(--border);
        }
        h2 { font-size: 28px; font-weight: 800; margin: 0 0 6px; }
        .subtitle { color: var(--text-secondary); font-size: 14px; margin-bottom: 28px; }
        .input-wrapper { position: relative; margin-bottom: 18px; }
        .input-wrapper i.main-icon { position: absolute; left: 16px; top: 50%; transform: translateY(-50%); color: #636366; }
        .input-wrapper input {
            width: 100%; padding: 16px 46px 16px 48px; background: var(--input-bg);
            border: 1px solid var(--border); border-radius: 16px; color: #fff; font-size: 15px; outline: none;
        }
        .input-wrapper input:focus { border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-glow); }
        .pass-toggle { position: absolute; right: 16px; top: 50%; transform: translateY(-50%); color: #636366; cursor: pointer; }
        .btn-submit {
            width: 100%; padding: 16px; background: var(--accent); border: none; border-radius: 16px;
            color: #fff; font-size: 16px; font-weight: 700; cursor: pointer; margin-top: 8px;
        }
        .lock-status-red {
            margin-top: 14px;
            padding: 10px 12px;
            border-radius: 12px;
            background: rgba(255, 59, 48, 0.14);
            border: 1px solid rgba(255, 59, 48, 0.45);
            text-align: center;
            color: #ff3b30;
            font-size: 13px;
            font-weight: 800;
            line-height: 1.45;
            display: none;
        }
        .footer-link { margin-top: 22px; font-size: 13px; color: var(--text-secondary); }
        .footer-link a { color: var(--accent); text-decoration: none; font-weight: 700; }
    </style>
</head>
<body>
    <div class="login-card animate__animated animate__zoomIn">
        <div class="brand-icon"><i class="fa-solid fa-shield-halved"></i></div>
        <h2>RDX KING HOST</h2>
        <p class="subtitle">Cloud Management & Security</p>

        <form id="authForm" onsubmit="handleAuth(event)">
            <div class="input-wrapper">
                <input type="email" name="email" placeholder="Email Address" required autocomplete="email">
                <i class="fa-solid fa-envelope-open main-icon"></i>
            </div>
            <div class="input-wrapper">
                <input type="password" name="password" id="passInput" placeholder="Password" required>
                <i class="fa-solid fa-key main-icon"></i>
                <i class="fa-solid fa-eye-slash pass-toggle" onclick="togglePassword()"></i>
            </div>
            <button type="submit" class="btn-submit" id="submitBtn">
                <span>Secure Sign In</span>
            </button>
            <div id="lockMsg" class="lock-status-red"></div>
        </form>

        <div class="footer-link">
            New here? <a href="/signup">Create an account</a>
        </div>
    </div>

    <script>
        let IS_MAINTENANCE = {{ 'true' if maintenance_mode else 'false' }};
        const DEFAULT_LOCK_MSG = {{ (lock_msg or 'अभी लॉगिन बंद है — यह RDX KING (Owner) की तरफ से लॉक किया गया है।') | tojson }};

        function showRedLockMessage(text) {
            const box = document.getElementById('lockMsg');
            box.textContent = text || DEFAULT_LOCK_MSG;
            box.style.display = 'block';
        }

        function togglePassword() {
            const input = document.getElementById('passInput');
            const icon = document.querySelector('.pass-toggle');
            if (input.type === 'password') {
                input.type = 'text';
                icon.classList.replace('fa-eye-slash', 'fa-eye');
            } else {
                input.type = 'password';
                icon.classList.replace('fa-eye', 'fa-eye-slash');
            }
        }

        document.addEventListener('DOMContentLoaded', () => {
            if (IS_MAINTENANCE) {
                showRedLockMessage(DEFAULT_LOCK_MSG);
            }
        });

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
                    IS_MAINTENANCE = true;
                    showRedLockMessage(data.msg || DEFAULT_LOCK_MSG);
                    btn.disabled = false;
                    btn.innerText = 'Secure Sign In';
                } else if (response.status === 200) {
                    Swal.fire({
                        icon: 'success', title: 'Identity Verified', text: 'Redirecting...',
                        timer: 1300, showConfirmButton: false, background: '#1c1c1e', color: '#fff'
                    });
                    setTimeout(() => window.location.href = data.url, 1100);
                } else if (response.status === 403) {
                    Swal.fire({
                        icon: 'error', title: 'Account Suspended',
                        text: data.msg || 'Contact @itzrdxking for appeal.',
                        showCancelButton: true,
                        confirmButtonText: 'Contact @itzrdxking',
                        cancelButtonText: 'Back',
                        background: '#1c1c1e', color: '#fff'
                    }).then((res) => {
                        if (res.isConfirmed) window.open('https://t.me/itzrdxking', '_blank');
                    });
                    btn.disabled = false;
                    btn.innerText = 'Secure Sign In';
                } else {
                    Swal.fire({
                        icon: 'warning', title: 'Auth Failed',
                        text: data.msg || 'Invalid credentials provided.',
                        background: '#1c1c1e', color: '#fff'
                    });
                    btn.disabled = false;
                    btn.innerText = 'Secure Sign In';
                }
            } catch (err) {
                Swal.fire({ icon: 'error', title: 'System Error', text: 'Unable to reach server.', background: '#1c1c1e', color: '#fff' });
                btn.disabled = false;
                btn.innerText = 'Secure Sign In';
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
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/animate.css/4.1.1/animate.min.css"/>
  <script src="https://cdn.jsdelivr.net/npm/sweetalert2@11"></script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;800&display=swap');
    :root {
      --bg: #050505; --card: rgba(18, 18, 22, 0.78); --accent: #007aff;
      --border: rgba(255, 255, 255, 0.08); --text-main: #ffffff; --text-dim: #a1a1aa;
    }
    * { box-sizing: border-box; outline: none; }
    body {
      margin: 0; font-family: 'Plus Jakarta Sans', sans-serif; background: var(--bg); color: var(--text-main);
      min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 20px;
    }
    .signup-box {
      background: var(--card); backdrop-filter: blur(14px); padding: 30px; border-radius: 24px;
      border: 1px solid var(--border); width: 100%; max-width: 450px;
    }
    .logo-area { text-align: center; margin-bottom: 22px; }
    .logo-icon {
      background: linear-gradient(135deg, #ff0055, #7000ff); width: 46px; height: 46px; border-radius: 12px;
      display: inline-flex; align-items: center; justify-content: center; color: #fff; margin-bottom: 10px; font-size: 20px;
    }
    h2 { margin: 0; font-weight: 800; }
    p { color: var(--text-dim); font-size: 13px; margin-top: 5px; }
    .form-group { margin-bottom: 14px; }
    .form-group label { display: block; font-size: 11px; font-weight: 700; color: var(--text-dim); margin-bottom: 6px; text-transform: uppercase; }
    .input-row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    input[type="text"], input[type="email"], input[type="password"] {
      width: 100%; padding: 12px 14px; background: rgba(255,255,255,0.05); border: 1px solid var(--border);
      border-radius: 12px; color: #fff; font-size: 14px;
    }
    input:focus { border-color: var(--accent); }
    .file-btn {
      background: rgba(255,255,255,0.05); border: 1px dashed var(--border); padding: 10px; border-radius: 12px;
      width: 100%; color: var(--text-dim); font-size: 12px; cursor: pointer; text-align: center;
    }
    .btn-signup {
      width: 100%; padding: 14px; background: var(--accent); color: #fff; border: none; border-radius: 12px;
      font-weight: 800; font-size: 14px; margin-top: 10px; cursor: pointer;
    }
    .lock-status-red {
      margin-top: 14px;
      padding: 10px 12px;
      border-radius: 12px;
      background: rgba(255, 59, 48, 0.14);
      border: 1px solid rgba(255, 59, 48, 0.45);
      text-align: center;
      color: #ff3b30;
      font-size: 13px;
      font-weight: 800;
      line-height: 1.45;
      display: none;
    }
    .footer-text { text-align: center; margin-top: 18px; font-size: 13px; color: var(--text-dim); }
    .footer-text a { color: var(--accent); text-decoration: none; font-weight: 700; }
  </style>
</head>
<body>
<div class="signup-box animate__animated animate__fadeInUp">
  <div class="logo-area">
    <div class="logo-icon"><i class="fas fa-bolt"></i></div>
    <h2>Create Account</h2>
    <p>Join RDX KING HOST • 1 Free Server Included</p>
  </div>

  <form id="signupForm" enctype="multipart/form-data">
    <div class="input-row">
      <div class="form-group">
        <label>First Name</label>
        <input type="text" name="fname" placeholder="Deepak" required>
      </div>
      <div class="form-group">
        <label>Last Name</label>
        <input type="text" name="lname" placeholder="Kumar" required>
      </div>
    </div>
    <div class="form-group">
      <label>Username</label>
      <input type="text" name="username" placeholder="itzrdxking" required>
    </div>
    <div class="form-group">
      <label>Email Address</label>
      <input type="email" name="email" placeholder="name@example.com" required>
    </div>
    <div class="input-row">
      <div class="form-group">
        <label>Password</label>
        <input type="password" name="password" placeholder="••••••••" required>
      </div>
      <div class="form-group">
        <label>Confirm</label>
        <input type="password" name="confirm_password" placeholder="••••••••" required>
      </div>
    </div>
    <div class="form-group">
      <label>Profile Picture (Optional)</label>
      <input type="file" name="pfp" id="pfp" style="display:none;" onchange="updateFileName(this)">
      <div class="file-btn" onclick="document.getElementById('pfp').click()" id="file-label">
        <i class="fas fa-image"></i> Click to upload photo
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
let IS_MAINTENANCE = {{ 'true' if maintenance_mode else 'false' }};
const DEFAULT_LOCK_MSG = {{ (lock_msg or 'अभी रजिस्टर बंद है — यह RDX KING (Owner) की तरफ से लॉक किया गया है।') | tojson }};

function showRedLockMessage(text) {
  const box = document.getElementById('lockMsg');
  box.textContent = text || DEFAULT_LOCK_MSG;
  box.style.display = 'block';
}

function updateFileName(input) {
  const label = document.getElementById('file-label');
  if (input.files.length > 0) {
    label.innerHTML = `<i class="fas fa-check"></i> ${input.files[0].name}`;
    label.style.color = '#fff';
  }
}

document.addEventListener('DOMContentLoaded', () => {
  if (IS_MAINTENANCE) {
    showRedLockMessage(DEFAULT_LOCK_MSG);
  }
});

document.getElementById('signupForm').onsubmit = async (e) => {
  e.preventDefault();
  if (IS_MAINTENANCE) {
    showRedLockMessage(DEFAULT_LOCK_MSG);
    return;
  }

  const formData = new FormData(e.target);
  const btn = document.getElementById('signupBtn');
  const orig = btn.innerText;
  btn.innerText = "CREATING ACCOUNT...";
  btn.disabled = true;

  try {
    const res = await fetch('/signup', { method: 'POST', body: formData });
    const result = await res.json();

    if (res.status === 503 || result.status === 'locked') {
      IS_MAINTENANCE = true;
      showRedLockMessage(result.msg || DEFAULT_LOCK_MSG);
      btn.innerText = orig;
      btn.disabled = false;
      return;
    }

    if (result.status === 'success') {
      Swal.fire({ title: 'Success!', text: 'Account created. You have 1 server limit.', icon: 'success', background: '#1c1c1e', color: '#fff' })
        .then(() => { window.location.href = result.url; });
    } else {
      Swal.fire({ title: 'Error', text: result.msg, icon: 'error', background: '#1c1c1e', color: '#fff' });
      btn.innerText = orig;
      btn.disabled = false;
    }
  } catch (err) {
    btn.innerText = orig;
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
  <title>RDX KING HOST | Ultra Pro Max</title>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.12/codemirror.min.css">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.12/theme/dracula.min.css">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/animate.css/4.1.1/animate.min.css"/>
  <script src="https://cdn.jsdelivr.net/npm/sweetalert2@11"></script>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.12/codemirror.min.js"></script>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.12/mode/python/python.min.js"></script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;800&family=JetBrains+Mono:wght@400;500&display=swap');
    :root {
      --bg: #050505; --card: rgba(18, 18, 22, 0.78); --accent: #007aff;
      --border: rgba(255, 255, 255, 0.08); --text-main: #ffffff; --text-dim: #a1a1aa;
      --glass: blur(12px); --terminal-bg: #0d0d0f;
    }
    * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
    body { margin: 0; font-family: 'Plus Jakarta Sans', sans-serif; background: var(--bg); color: var(--text-main); min-height: 100vh; }
    .topbar { display: flex; justify-content: space-between; padding: 12px 20px; background: rgba(10,10,12,0.85); backdrop-filter: var(--glass); position: sticky; top: 0; z-index: 1000; border-bottom: 1px solid var(--border); }
    .logo-box { display: flex; align-items: center; gap: 10px; font-weight: 800; }
    .logo-icon { background: linear-gradient(135deg, #ff0055, #7000ff); width: 32px; height: 32px; border-radius: 8px; display: flex; align-items: center; justify-content: center; color: #fff; }
    .container { padding: 20px 15px; max-width: 820px; margin: auto; }
    #console-wrapper { background: var(--terminal-bg); border-radius: 12px; border: 1px solid #2a2a2e; overflow: hidden; margin-bottom: 15px; }
    .terminal-header { background: #1a1a1d; padding: 8px 15px; border-bottom: 1px solid #2a2a2e; display: flex; justify-content: space-between; font-family: 'JetBrains Mono'; font-size: 11px; color: #888; }
    #console { height: 280px; padding: 15px; overflow-y: auto; font-family: 'JetBrains Mono', monospace; font-size: 12px; line-height: 1.5; color: #d1d1d1; white-space: pre-wrap; }
    .terminal-input-area { background: #121214; padding: 10px 15px; border-top: 1px solid #2a2a2e; display: flex; align-items: center; gap: 10px; }
    .terminal-input-area input { background: transparent; border: none; color: #32d74b; flex: 1; font-family: 'JetBrains Mono'; font-size: 13px; outline: none; }
    .srv-card { background: var(--card); border-radius: 18px; padding: 15px; margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center; gap: 12px; border: 1px solid var(--border); }
    .btn { padding: 10px 15px; border-radius: 12px; border: none; font-weight: 700; cursor: pointer; display: inline-flex; align-items: center; gap: 8px; font-size: 13px; }
    .btn-blue { background: var(--accent); color: #fff; }
    .btn-gray { background: #1c1c1e; color: #fff; border: 1px solid var(--border); }
    .btn-del { background: rgba(255, 69, 58, 0.14); color: #ff453a; border: 1px solid rgba(255, 69, 58, 0.35); }
    .file-item { display: flex; justify-content: space-between; align-items: center; padding: 12px 15px; border-bottom: 1px solid var(--border); cursor: pointer; }
    .menu-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.8); display: none; z-index: 5000; align-items: center; justify-content: center; }
    .menu-content { background: #1c1c22; width: 280px; border-radius: 20px; border: 1px solid var(--border); overflow: hidden; }
    .menu-item { padding: 14px 20px; color: #fff; cursor: pointer; display: flex; align-items: center; gap: 12px; border-bottom: 1px solid rgba(255,255,255,0.04); }
    #editor { display: none; position: fixed; inset: 0; background: var(--bg); z-index: 6000; padding: 15px; }
    .CodeMirror { height: 84vh; border-radius: 12px; font-size: 14px; }
  </style>
</head>
<body>

<div class="topbar">
  <div class="logo-box">
    <div class="logo-icon"><i class="fas fa-bolt"></i></div>
    <span>RDX KING HOST</span>
  </div>
  <div style="display:flex; gap:10px;">
    {% if is_admin_view %}
    <button class="btn btn-gray" onclick="location.href='/admin/panel'"><i class="fas fa-arrow-left"></i> Admin</button>
    {% endif %}
    <button class="btn btn-gray" onclick="location.href='/logout'"><i class="fas fa-sign-out-alt"></i></button>
  </div>
</div>

<div class="container" id="homeView">
  <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:18px;">
    <div>
      <h2 style="margin:0;">Instances</h2>
      <small id="limitInfo" style="color:var(--text-dim);"></small>
    </div>
    <button class="btn btn-blue" onclick="createServer()"><i class="fas fa-plus"></i> Create</button>
  </div>
  <div id="srvList"></div>
</div>

<div class="container" id="manageView" style="display:none;">
  <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:15px;">
    <button class="btn btn-gray" onclick="location.reload()"><i class="fas fa-arrow-left"></i></button>
    <div id="vUptime" style="font-size:11px; font-family:'JetBrains Mono'; color:var(--text-dim);">OFFLINE</div>
  </div>

  <div style="display:grid; grid-template-columns: 1fr 1fr 1fr; gap:10px; margin-bottom:15px;">
    <button class="btn btn-blue" style="justify-content:center" onclick="srvAction('start')"><i class="fas fa-play"></i> START</button>
    <button class="btn btn-gray" style="justify-content:center" onclick="srvAction('restart')"><i class="fas fa-sync"></i> RESTART</button>
    <button class="btn btn-del" style="justify-content:center" onclick="srvAction('stop')"><i class="fas fa-stop"></i> STOP</button>
  </div>

  <div id="console-wrapper">
    <div class="terminal-header">
      <span><i class="fas fa-terminal"></i> CONSOLE</span>
      <span id="vSrvName" style="color:var(--accent)">-</span>
    </div>
    <div id="console"></div>
    <div class="terminal-input-area">
      <span style="color:var(--accent); font-weight:bold;">$</span>
      <input type="text" id="termCmd" placeholder="e.g. pip install requests" onkeydown="if(event.key==='Enter') sendConsoleCommand()">
    </div>
  </div>

  <div style="background:var(--card); border-radius:18px; border:1px solid var(--border); overflow:hidden;">
    <div style="padding:15px; background:rgba(255,255,255,0.03); border-bottom:1px solid var(--border); display:flex; justify-content:space-between; align-items:center;">
      <span style="font-weight:800; font-size:13px;">FILE MANAGER</span>
      <div style="display:flex; gap:8px;">
        <button class="btn btn-gray" style="padding:6px 10px" onclick="document.getElementById('fUp').click()"><i class="fas fa-upload"></i></button>
        <button class="btn btn-gray" style="padding:6px 10px" onclick="createNew('file')"><i class="fas fa-plus"></i></button>
        <input type="file" id="fUp" hidden onchange="uploadFile(this)">
      </div>
    </div>
    <div id="fileList"></div>
  </div>
</div>

<div class="menu-overlay" id="menuOverlay" onclick="this.style.display='none'">
  <div class="menu-content" onclick="event.stopPropagation()">
    <div class="menu-item" id="btnEdit"><i class="fas fa-edit"></i> Edit File</div>
    <div class="menu-item" id="btnRename"><i class="fas fa-pen"></i> Rename</div>
    <div class="menu-item" id="btnUnzip"><i class="fas fa-box-open"></i> Unzip</div>
    <div class="menu-item" id="btnDelete" style="color:#ff453a"><i class="fas fa-trash"></i> Delete</div>
  </div>
</div>

<div id="editor">
  <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:15px;">
    <span id="edFile" style="font-family:'JetBrains Mono'; font-size:13px;"></span>
    <div style="display:flex; gap:10px;">
      <button class="btn btn-gray" onclick="closeEditor()">CLOSE</button>
      <button class="btn btn-blue" onclick="saveFile()">SAVE CHANGES</button>
    </div>
  </div>
  <textarea id="edText"></textarea>
</div>

<script>
const IS_ADMIN_VIEW = {{ 'true' if is_admin_view else 'false' }};
const ADMIN_FOLDER = {{ (admin_folder or '') | tojson }};
let curSrv = null, logItv = null, currentSubPath = "", editorInstance = null;

async function loadSrv() {
  if (IS_ADMIN_VIEW && ADMIN_FOLDER) {
    openSrv({ name: ADMIN_FOLDER, folder: ADMIN_FOLDER });
    return;
  }
  const r = await fetch('/servers');
  const d = await r.json();
  const srvs = d.servers || [];
  document.getElementById('limitInfo').innerText = `Servers: ${srvs.length} / ${d.server_limit ?? 1}`;
  document.getElementById('srvList').innerHTML = srvs.map(s => `
    <div class="srv-card animate__animated animate__fadeInUp">
      <div onclick='openSrv(${JSON.stringify(s)})' style="cursor:pointer; flex:1; min-width:0;">
        <div style="font-weight:800; font-size:16px;">${s.name}</div>
        <div style="font-size:11px; color:var(--text-dim); margin-top:4px;">${s.folder}</div>
        <div style="font-size:10px; color:${s.online ? '#32d74b' : '#8e8e93'}; margin-top:4px;">
          ${s.online ? 'RUNNING' : 'OFFLINE'} • ${s.cpu} | ${s.ram}
        </div>
      </div>
      <button class="btn btn-del" onclick="event.stopPropagation(); deleteMyServer('${s.folder}', '${s.name}')">
        <i class="fas fa-trash"></i> Delete
      </button>
    </div>`).join('') || `<div class="srv-card" style="color:var(--text-dim);">No servers created yet. Tap Create.</div>`;
}

async function deleteMyServer(folder, name) {
  const res = await Swal.fire({
    title: 'Delete Server?',
    text: `${name} (${folder}) permanently delete ho jayega.`,
    icon: 'warning',
    showCancelButton: true,
    confirmButtonColor: '#ff453a',
    background: '#1c1c1e',
    color: '#fff'
  });
  if (res.isConfirmed) {
    const r = await fetch(`/server/delete/${folder}`, { method: 'POST' });
    const d = await r.json();
    if (d.status === 'deleted') {
      notify('Server Deleted');
      loadSrv();
    } else {
      Swal.fire('Error', d.msg || 'Could not delete server', 'error');
    }
  }
}

function openSrv(s) {
  curSrv = s;
  currentSubPath = "";
  document.getElementById('homeView').style.display = 'none';
  document.getElementById('manageView').style.display = 'block';
  document.getElementById('vSrvName').innerText = s.name;
  loadFiles();
  startLogs();
}

async function unzipAction(name) {
  Swal.fire({ title: 'Extracting...', allowOutsideClick: false, didOpen: () => Swal.showLoading() });
  const res = await fetch(`/files/unzip/${curSrv.folder}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, path: currentSubPath })
  });
  const d = await res.json();
  Swal.close();
  if (d.status === 'success') { loadFiles(); notify("Extracted!"); } else { Swal.fire('Error', d.msg, 'error'); }
}

function startLogs() {
  if (logItv) clearInterval(logItv);
  logItv = setInterval(async () => {
    if (!curSrv) return;
    const r = await fetch(`/server/log/${curSrv.folder}`);
    const d = await r.json();
    const c = document.getElementById('console');
    if (d.log && d.log !== c.getAttribute('data-raw')) {
      c.setAttribute('data-raw', d.log);
      c.innerText = d.log;
      c.scrollTop = c.scrollHeight;
    }
    document.getElementById('vUptime').innerText = d.online ? 'UPTIME: ' + d.uptime : 'OFFLINE';
  }, 1000);
}

async function loadFiles() {
  const r = await fetch(`/files/list/${curSrv.folder}?path=${encodeURIComponent(currentSubPath)}`);
  const d = await r.json();
  document.getElementById('fileList').innerHTML = d.map(f => `
    <div class="file-item" onclick="${f.is_dir ? `enterFolder('${f.name}')` : ''}">
      <span><i class="fas ${f.is_dir ? 'fa-folder' : 'fa-file'}"></i> ${f.name}</span>
      <i class="fas fa-ellipsis-v" onclick="event.stopPropagation(); openFileMenu('${f.name}', ${f.is_zip}, ${f.is_dir})"></i>
    </div>`).join('') || `<div class="file-item" style="color:var(--text-dim);">Empty directory</div>`;
}

function openFileMenu(name, isZip, isDir) {
  document.getElementById('btnEdit').style.display = isDir ? 'none' : 'flex';
  document.getElementById('btnUnzip').style.display = isZip ? 'flex' : 'none';
  document.getElementById('btnEdit').onclick = () => { document.getElementById('menuOverlay').style.display='none'; editFile(name); };
  document.getElementById('btnUnzip').onclick = () => { document.getElementById('menuOverlay').style.display='none'; unzipAction(name); };
  document.getElementById('btnDelete').onclick = () => { document.getElementById('menuOverlay').style.display='none'; deleteFile(name); };
  document.getElementById('btnRename').onclick = () => { document.getElementById('menuOverlay').style.display='none'; renameFile(name); };
  document.getElementById('menuOverlay').style.display = 'flex';
}

function enterFolder(n) { currentSubPath += (currentSubPath === "" ? "" : "/") + n; loadFiles(); }
async function srvAction(a) {
  const r = await fetch(`/server/action/${curSrv.folder}/${a}`, { method: 'POST' });
  const d = await r.json();
  if (d.msg) Swal.fire('Notice', d.msg, 'info');
}
async function createServer() {
  const { value: n } = await Swal.fire({ title: 'Server Name', input: 'text', background: '#1c1c1e', color: '#fff' });
  if (n) {
    const r = await fetch('/add', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: n }) });
    const d = await r.json();
    if (d.status === 'success') loadSrv();
    else Swal.fire('Limit Notice', d.msg || 'Could not create', 'warning');
  }
}

async function editFile(n) {
  const res = await fetch(`/files/read/${curSrv.folder}?name=${encodeURIComponent(n)}&path=${encodeURIComponent(currentSubPath)}`);
  const data = await res.json();
  document.getElementById('edFile').innerText = n;
  document.getElementById('edText').value = data.content || "";
  document.getElementById('editor').style.display = 'block';
  if (!editorInstance) {
    editorInstance = CodeMirror.fromTextArea(document.getElementById('edText'), { mode: "python", theme: "dracula", lineNumbers: true });
  } else {
    editorInstance.setValue(data.content || "");
  }
}

async function saveFile() {
  const n = document.getElementById('edFile').innerText;
  const c = editorInstance.getValue();
  await fetch(`/files/save/${curSrv.folder}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: n, content: c, path: currentSubPath }) });
  closeEditor();
  notify("Saved");
}

async function uploadFile(input) {
  if (!input.files[0]) return;
  let fd = new FormData();
  fd.append("file", input.files[0]);
  fd.append("path", currentSubPath);
  await fetch(`/files/upload/${curSrv.folder}`, { method: 'POST', body: fd });
  loadFiles();
  notify("Uploaded");
}

async function createNew(type) {
  const { value: n } = await Swal.fire({ title: 'New ' + type, input: 'text', background: '#1c1c1e', color: '#fff' });
  if (n) {
    const url = type === 'file' ? `/files/create-file/${curSrv.folder}` : `/files/create-folder/${curSrv.folder}`;
    await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: n, path: currentSubPath }) });
    loadFiles();
  }
}

async function renameFile(oldName) {
  const { value: newName } = await Swal.fire({ title: 'Rename', input: 'text', inputValue: oldName, background: '#1c1c1e', color: '#fff' });
  if (newName && newName !== oldName) {
    await fetch(`/files/rename/${curSrv.folder}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ old: oldName, new: newName, path: currentSubPath }) });
    loadFiles();
  }
}

async function deleteFile(n) {
  const res = await Swal.fire({ title: 'Delete?', text: n, icon: 'warning', showCancelButton: true, background: '#1c1c1e', color: '#fff' });
  if (res.isConfirmed) {
    await fetch(`/files/delete-bulk/${curSrv.folder}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ names: [n], path: currentSubPath }) });
    loadFiles();
  }
}

async function sendConsoleCommand() {
  const inp = document.getElementById('termCmd');
  const cmd = inp.value.trim();
  if (!cmd || !curSrv) return;
  const r = await fetch(`/server/command/${curSrv.folder}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ command: cmd }) });
  const d = await r.json();
  if (d.status === 'blocked') Swal.fire('Blocked', d.msg || 'Unsafe command blocked', 'warning');
  inp.value = '';
}

function closeEditor() { document.getElementById('editor').style.display = 'none'; }
function notify(t) { Swal.fire({ toast: true, position: 'top-end', timer: 1800, title: t, showConfirmButton: false, icon: 'success', background: '#1c1c1e', color: '#fff' }); }

document.addEventListener('DOMContentLoaded', loadSrv);
</script>
</body>
</html>
"""

ADMIN_LOGIN_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=0">
  <title>Admin Access | RDX KING HOST</title>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
  <script src="https://cdn.jsdelivr.net/npm/sweetalert2@11"></script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&display=swap');
    :root {
      --admin-accent: #af52de; --admin-glow: rgba(175, 82, 222, 0.3);
      --bg: #050505; --glass: rgba(255, 255, 255, 0.03); --border: rgba(255, 255, 255, 0.08);
    }
    * { margin: 0; padding: 0; box-sizing: border-box; font-family: 'Plus Jakarta Sans', sans-serif; }
    body {
      background-color: var(--bg); height: 100vh; display: flex;
      align-items: center; justify-content: center; padding: 20px; overflow: hidden;
    }
    .admin-box {
      background: var(--glass); backdrop-filter: blur(25px); padding: 45px 34px; border-radius: 30px;
      width: 100%; max-width: 400px; border: 1px solid var(--border); text-align: center;
    }
    .brand-icon {
      width: 68px; height: 68px; background: rgba(175, 82, 222, 0.12); border-radius: 20px;
      border: 1px solid rgba(175, 82, 222, 0.25); display: flex; align-items: center; justify-content: center;
      margin: 0 auto 22px; font-size: 28px; color: var(--admin-accent);
    }
    h2 { color: #fff; font-size: 25px; font-weight: 800; margin-bottom: 6px; }
    p.desc { color: #86868b; font-size: 13px; margin-bottom: 28px; }
    .input-wrapper { position: relative; margin-bottom: 18px; }
    .input-wrapper i { position: absolute; left: 16px; top: 50%; transform: translateY(-50%); color: #666; }
    input {
      width: 100%; padding: 15px 15px 15px 46px; background: rgba(255,255,255,0.04);
      border: 1px solid var(--border); border-radius: 15px; color: #fff; font-size: 15px; outline: none;
    }
    input:focus { border-color: var(--admin-accent); }
    button {
      background: linear-gradient(135deg, #af52de, #6a11cb); color: #fff; border: none; width: 100%; padding: 16px;
      border-radius: 15px; font-weight: 700; font-size: 15px; cursor: pointer; margin-top: 8px;
    }
    .admin-toast { background: rgba(15, 10, 20, 0.95) !important; border: 1px solid rgba(175, 82, 222, 0.35) !important; color: #fff !important; }
  </style>
</head>
<body>
  <div class="admin-box">
    <div class="brand-icon"><i class="fas fa-user-shield"></i></div>
    <h2>Admin Portal</h2>
    <p class="desc">RDX KING Authority Restricted Area</p>

    <form method="POST" action="/admin-login" id="adminForm" onsubmit="handleAdminLogin()">
      <div class="input-wrapper">
        <input name="username" placeholder="Admin Username" required>
        <i class="fas fa-user"></i>
      </div>
      <div class="input-wrapper">
        <input name="password" type="password" placeholder="Master Password" required>
        <i class="fas fa-key"></i>
      </div>
      <button type="submit" id="btnTxt">Authorize Access <i class="fas fa-unlock"></i></button>
    </form>
  </div>

  <script>
    function handleAdminLogin() {
      const btn = document.getElementById('btnTxt');
      btn.disabled = true;
      btn.innerHTML = '<i class="fas fa-circle-notch fa-spin"></i> Verifying...';
    }
    {% if error %}
    Swal.fire({
      toast: true, position: 'top-end', showConfirmButton: false, timer: 3000,
      icon: 'error', title: 'Invalid Admin Credentials',
      customClass: { popup: 'admin-toast' }
    });
    {% endif %}
  </script>
</body>
</html>
"""

ADMIN_PANEL_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=0">
  <title>RDX KING HOST | Admin Control Center</title>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/animate.css/4.1.1/animate.min.css"/>
  <script src="https://cdn.jsdelivr.net/npm/sweetalert2@11"></script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
    :root {
      --bg: #050505;
      --card: rgba(20, 22, 29, 0.86);
      --border: rgba(255, 255, 255, 0.08);
      --accent: #007aff;
      --success: #30d158;
      --danger: #ff453a;
      --text-main: #ffffff;
      --text-dim: #9ea3ae;
    }
    * { box-sizing: border-box; outline: none; }
    body {
      margin: 0;
      font-family: 'Plus Jakarta Sans', sans-serif;
      background: var(--bg);
      color: var(--text-main);
      min-height: 100vh;
    }
    .topbar {
      position: sticky;
      top: 0;
      z-index: 40;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      padding: 16px 22px;
      background: rgba(10, 12, 16, 0.92);
      backdrop-filter: blur(16px);
      border-bottom: 1px solid var(--border);
    }
    .brand { display: flex; align-items: center; gap: 12px; }
    .brand-badge {
      width: 42px; height: 42px; border-radius: 12px;
      background: linear-gradient(135deg, #007aff, #5856d6);
      display: flex; align-items: center; justify-content: center; font-size: 18px;
    }
    .brand h1 { margin: 0; font-size: 18px; font-weight: 800; }
    .brand p { margin: 2px 0 0; font-size: 12px; color: var(--text-dim); }
    .top-actions { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
    .btn {
      border: 1px solid var(--border);
      background: rgba(255,255,255,0.06);
      color: #fff;
      padding: 10px 14px;
      border-radius: 12px;
      font-weight: 700;
      font-size: 12px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 7px;
      text-decoration: none;
    }
    .btn-primary { background: var(--accent); border-color: transparent; }
    .btn-success { background: rgba(48,209,88,0.16); color: var(--success); border-color: rgba(48,209,88,0.35); }
    .btn-danger { background: rgba(255,69,58,0.16); color: var(--danger); border-color: rgba(255,69,58,0.35); }
    .container { max-width: 1360px; margin: 0 auto; padding: 22px; }
    .stats-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 14px;
      margin-bottom: 22px;
    }
    .stat-card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 18px;
      padding: 16px;
    }
    .stat-label { font-size: 11px; color: var(--text-dim); text-transform: uppercase; font-weight: 700; }
    .stat-val { font-size: 24px; font-weight: 800; margin-top: 6px; }
    .tabs { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 18px; }
    .tab-btn {
      padding: 10px 16px; border-radius: 12px; border: 1px solid var(--border);
      background: rgba(255,255,255,0.04); color: var(--text-dim); font-weight: 700; font-size: 13px; cursor: pointer;
    }
    .tab-btn.active { background: var(--accent); color: #fff; border-color: transparent; }
    .panel-card {
      background: var(--card); border: 1px solid var(--border);
      border-radius: 20px; padding: 18px; margin-bottom: 20px;
    }
    .table-wrap { overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; min-width: 820px; }
    th, td { padding: 12px 10px; border-bottom: 1px solid var(--border); text-align: left; font-size: 13px; vertical-align: middle; }
    th { color: var(--text-dim); font-size: 11px; text-transform: uppercase; }
    .badge { padding: 4px 9px; border-radius: 999px; font-size: 11px; font-weight: 700; display: inline-block; }
    .badge-on { background: rgba(48,209,88,0.16); color: var(--success); }
    .badge-off { background: rgba(255,69,58,0.16); color: var(--danger); }
    .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 18px; }
    input {
      width: 100%; padding: 11px 13px; border-radius: 12px;
      border: 1px solid var(--border); background: rgba(255,255,255,0.05); color: #fff; font-size: 13px; margin-bottom: 12px;
    }
    label { display: block; font-size: 11px; font-weight: 700; color: var(--text-dim); text-transform: uppercase; margin-bottom: 6px; }
  </style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <div class="brand-badge"><i class="fa-solid fa-crown"></i></div>
      <div>
        <h1>RDX KING HOST ADMIN</h1>
        <p>Full Control Panel • @itzrdxking</p>
      </div>
    </div>
    <div class="top-actions">
      <button id="maintToggleBtn" class="btn btn-danger" onclick="toggleMaintenance()">
        <i class="fa-solid fa-screwdriver-wrench"></i> Maintenance: OFF
      </button>
      <a href="/logout" class="btn"><i class="fa-solid fa-right-from-bracket"></i> Logout</a>
    </div>
  </div>

  <div class="container">
    <div class="stats-grid">
      <div class="stat-card"><div class="stat-label">Total Users</div><div class="stat-val" id="statUsers">0</div></div>
      <div class="stat-card"><div class="stat-label">Total Servers</div><div class="stat-val" id="statServers">0</div></div>
      <div class="stat-card"><div class="stat-label">Active Nodes</div><div class="stat-val" id="statActive">0</div></div>
      <div class="stat-card"><div class="stat-label">CPU / RAM</div><div class="stat-val" id="statSys">0% / 0%</div></div>
    </div>

    <div class="tabs">
      <button class="tab-btn active" onclick="switchTab('servers', this)">All Servers</button>
      <button class="tab-btn" onclick="switchTab('users', this)">Users & Limit</button>
      <button class="tab-btn" onclick="switchTab('settings', this)">Admin Credentials</button>
    </div>

    <div id="tab-servers" class="panel-card">
      <h3 style="margin-top:0;">All Hosted Servers</h3>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Server</th>
              <th>Owner</th>
              <th>Email / Password</th>
              <th>Status</th>
              <th>Uptime / CPU / RAM</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody id="serversTbody"></tbody>
        </table>
      </div>
    </div>

    <div id="tab-users" class="panel-card" style="display:none;">
      <h3 style="margin-top:0;">Update User Server Limit (By Gmail)</h3>
      <div class="grid-2" style="margin-bottom:18px;">
        <div>
          <label>User Gmail Address</label>
          <input type="email" id="limitEmail" placeholder="user@example.com">
        </div>
        <div>
          <label>New Server Limit</label>
          <input type="number" id="limitValue" min="0" placeholder="3">
        </div>
      </div>
      <button class="btn btn-primary" onclick="updateLimitByGmail()"><i class="fa-solid fa-envelope"></i> Save Limit via Gmail</button>

      <hr style="border-color:var(--border); margin:22px 0;">
      <h3 style="margin-top:0;">Registered Users</h3>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>User</th>
              <th>Email</th>
              <th>Limit</th>
              <th>Servers</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody id="usersTbody"></tbody>
        </table>
      </div>
    </div>

    <div id="tab-settings" class="panel-card" style="display:none;">
      <h3 style="margin-top:0;">Change Admin Credentials</h3>
      <div class="grid-2">
        <div>
          <label>New Admin Username</label>
          <input type="text" id="newAdminUser" placeholder="New username">
        </div>
        <div>
          <label>New Admin Password</label>
          <input type="password" id="newAdminPass" placeholder="New password">
        </div>
      </div>
      <button class="btn btn-primary" onclick="changeAdminCreds()">Update Credentials</button>
    </div>
  </div>

  <script>
    let maintenanceEnabled = false;
    let togglingMaint = false;

    function switchTab(tab, btn) {
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      document.getElementById('tab-servers').style.display = tab === 'servers' ? 'block' : 'none';
      document.getElementById('tab-users').style.display = tab === 'users' ? 'block' : 'none';
      document.getElementById('tab-settings').style.display = tab === 'settings' ? 'block' : 'none';
    }

    function renderMaintBtn() {
      const btn = document.getElementById('maintToggleBtn');
      if (maintenanceEnabled) {
        btn.className = 'btn btn-success';
        btn.innerHTML = '<i class="fa-solid fa-screwdriver-wrench"></i> Maintenance: ON';
      } else {
        btn.className = 'btn btn-danger';
        btn.innerHTML = '<i class="fa-solid fa-screwdriver-wrench"></i> Maintenance: OFF';
      }
    }

    async function toggleMaintenance() {
      if (togglingMaint) return;
      togglingMaint = true;
      const nextState = !maintenanceEnabled;
      try {
        const res = await fetch('/admin/maintenance', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ enabled: nextState ? 1 : 0 })
        });
        const data = await res.json();
        if (data.status === 'success') {
          maintenanceEnabled = Boolean(data.maintenance_mode);
          renderMaintBtn();
          Swal.fire({ icon: 'success', title: maintenanceEnabled ? 'Maintenance ON' : 'Maintenance OFF', background: '#1c1c1e', color: '#fff', timer: 1200, showConfirmButton: false });
        }
      } finally {
        togglingMaint = false;
      }
    }

    async function loadStats() {
      if (togglingMaint) return;
      const res = await fetch('/admin/stats');
      if (!res.ok) return;
      const data = await res.json();
      maintenanceEnabled = Boolean(data.maintenance_mode);
      renderMaintBtn();
      document.getElementById('statUsers').textContent = (data.users || []).length;
      document.getElementById('statServers').textContent = data.total_servers ?? 0;
      document.getElementById('statActive').textContent = data.active_nodes ?? 0;
      document.getElementById('statSys').textContent = `${data.sys_cpu || '0%'} / ${data.sys_ram || '0%'}`;

      const utb = document.getElementById('usersTbody');
      utb.innerHTML = (data.users || []).map(u => `
        <tr>
          <td>#${u.id}</td>
          <td>${u.fname || ''} ${u.lname || ''} (@${u.username || '-'})</td>
          <td>${u.email || '-'}</td>
          <td>${u.server_limit}</td>
          <td>${u.srv_count} (${u.active_srvs} online)</td>
          <td>
            <a class="btn" href="/admin/manage-user/${u.id}">Manage</a>
            <button class="btn btn-danger" onclick="deleteUser(${u.id})">Delete</button>
          </td>
        </tr>
      `).join('');
    }

    async function loadServers() {
      if (togglingMaint) return;
      const res = await fetch('/admin/all-servers');
      if (!res.ok) return;
      const data = await res.json();
      const stb = document.getElementById('serversTbody');
      stb.innerHTML = (data.servers || []).map(s => `
        <tr>
          <td><strong>${s.name}</strong><br><small style="color:var(--text-dim)">${s.folder}</small></td>
          <td>${s.owner_name} (@${s.username})</td>
          <td>${s.email}<br><small style="color:var(--text-dim)">${s.password}</small></td>
          <td><span class="badge ${s.online ? 'badge-on' : 'badge-off'}">${s.online ? 'Online' : 'Offline'}</span></td>
          <td>${s.uptime} • ${s.cpu} • ${s.ram}</td>
          <td>
            <a class="btn" href="/admin/files/${s.folder}">Files</a>
            <button class="btn btn-danger" onclick="deleteServer(${s.server_id})">Delete</button>
          </td>
        </tr>
      `).join('');
    }

    async function updateLimitByGmail() {
      const email = document.getElementById('limitEmail').value.trim();
      const limit = document.getElementById('limitValue').value;
      const res = await fetch('/admin/user/update', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, limit })
      });
      const data = await res.json();
      Swal.fire({ icon: data.status === 'success' ? 'success' : 'error', title: data.msg || 'Done', background: '#1c1c1e', color: '#fff' });
      loadStats();
    }

    async function changeAdminCreds() {
      const username = document.getElementById('newAdminUser').value.trim();
      const password = document.getElementById('newAdminPass').value;
      const res = await fetch('/admin/change-credentials', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password })
      });
      const data = await res.json();
      Swal.fire({ icon: data.status === 'success' ? 'success' : 'error', title: data.msg || 'Updated', background: '#1c1c1e', color: '#fff' });
    }

    async function deleteServer(sid) {
      await fetch(`/admin/delete-server/${sid}`, { method: 'POST' });
      loadServers();
      loadStats();
    }

    async function deleteUser(uid) {
      await fetch(`/admin/delete-user/${uid}`, { method: 'POST' });
      loadUsersAndRefresh();
    }

    function loadUsersAndRefresh() {
      loadStats();
      loadServers();
    }

    loadStats();
    loadServers();
    setInterval(loadUsersAndRefresh, 5000);
  </script>
</body>
</html>
"""

ADMIN_MANAGE_USER_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=0">
  <title>RDX KING HOST | Manage User</title>
  <style>
    body { margin:0; font-family:sans-serif; background:#050505; color:#fff; padding:20px; }
    .card { background:#14161d; border:1px solid rgba(255,255,255,0.09); border-radius:18px; padding:18px; max-width:720px; margin:0 auto; }
    .row { display:flex; justify-content:space-between; align-items:center; padding:10px 0; border-bottom:1px solid rgba(255,255,255,0.08); }
    a, button { color:#fff; background:#007aff; border:none; border-radius:10px; padding:8px 12px; text-decoration:none; cursor:pointer; font-weight:700; }
  </style>
</head>
<body>
  <div class="card">
    <a href="/admin/panel">← Back to Admin Panel</a>
    <h2 style="margin:14px 0 4px;">{{ user['fname'] or '' }} {{ user['lname'] or '' }} (@{{ user['username'] or '-' }})</h2>
    <p style="color:#9ea3ae; margin:0 0 16px;">{{ user['email'] or '-' }} • Limit: {{ user['server_limit'] }}</p>
    {% for s in servers %}
    <div class="row">
      <div><strong>{{ s.name }}</strong> <small style="color:#9ea3ae;">({{ s.folder }})</small></div>
      <div>{{ 'Online' if s.online else 'Offline' }} • <a href="/admin/files/{{ s.folder }}">Files</a></div>
    </div>
    {% else %}
    <p style="color:#9ea3ae;">No servers found for this user.</p>
    {% endfor %}
  </div>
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
    "web/admin_manage_user.html": ADMIN_MANAGE_USER_HTML,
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
        db.execute(
            'INSERT INTO admin_settings (id, username, password, maintenance_mode) VALUES (1, "neverexits", "1100", 0)'
        )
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
    app = Flask(
        __name__,
        static_folder=os.path.join(BASE_DIR, "static"),
    )
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "rdx_king_host_secure_key_9921")
    app.config["BASE_STORAGE"] = os.path.join(BASE_DIR, "storage", "instances")
    app.config["UPLOAD_FOLDER"] = os.path.join(BASE_DIR, "static", "uploads")
    app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024

    os.makedirs(app.config["BASE_STORAGE"], exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    init_db()
    socketio.init_app(app)

    def render_page(template_name, **ctx):
        html_src = TEMPLATES_MAP.get(template_name) or TEMPLATES_MAP.get(os.path.basename(template_name))
        if html_src is not None:
            return render_template_string(html_src, **ctx)
        return render_template_string(INDEX_HTML, **ctx)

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
        return bool(row and int(row["maintenance_mode"] or 0) == 1)

    @app.route("/")
    def home():
        return render_page("index.html"), 200

    @app.route("/signup", methods=["GET", "POST"])
    def signup():
        maint = is_maintenance_on()
        if request.method == "POST":
            if maint:
                return jsonify({"status": "locked", "msg": SIGNUP_LOCK_MSG}), 503

            fname = (request.form.get("fname") or "").strip()
            lname = (request.form.get("lname") or "").strip()
            username = (request.form.get("username") or "").strip()
            email = (request.form.get("email") or "").strip().lower()
            pwd = request.form.get("password") or ""
            cpwd = request.form.get("confirm_password") or ""
            pfp = request.files.get("pfp")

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

            pfp_name = "default.png"
            if pfp and pfp.filename:
                pfp_name = secure_filename(pfp.filename) or "default.png"
                pfp.save(os.path.join(app.config["UPLOAD_FOLDER"], pfp_name))

            db.execute(
                """INSERT INTO users
                (fname, lname, username, email, password, pfp, server_limit, role, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (fname, lname, username, email, pwd, pfp_name, 1, "free", "active"),
            )
            db.commit()
            db.close()
            return jsonify({"status": "success", "url": url_for("login")})

        return render_page("web/signup.html", maintenance_mode=maint, lock_msg=SIGNUP_LOCK_MSG)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        maint = is_maintenance_on()
        if request.method == "POST":
            if maint:
                return jsonify({"status": "locked", "msg": LOGIN_LOCK_MSG}), 503

            data = request.get_json(silent=True) or {}
            identifier = (
                request.form.get("email")
                or request.form.get("username")
                or data.get("email")
                or data.get("username")
                or ""
            ).strip().lower()
            pwd = request.form.get("password") or data.get("password") or ""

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
        return render_page("web/dashboard.html", user=user, is_admin_view=False, admin_folder="")

    @app.route("/ticket/create", methods=["POST"])
    def create_ticket():
        if "user_id" not in session:
            return jsonify({"status": "error"}), 401
        d = request.json or {}
        db = get_db()
        db.execute(
            "INSERT INTO tickets (user_id, subject, message) VALUES (?,?,?)",
            (session["user_id"], d.get("subject", ""), d.get("message", "")),
        )
        db.commit()
        db.close()
        return jsonify({"status": "success"})

    @app.route("/admin-login", methods=["GET", "POST"])
    def admin_login():
        if request.method == "POST":
            user = (request.form.get("username") or "").strip()
            pwd = request.form.get("password") or ""
            db = get_db()
            admin = db.execute(
                "SELECT * FROM admin_settings WHERE username=? AND password=?", (user, pwd)
            ).fetchone()
            db.close()
            if admin:
                session["admin_logged"] = True
                return redirect(url_for("admin_panel"))
            return render_page("web/admin_login.html", error=True)
        return render_page("web/admin_login.html", error=False)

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
        total_cpu = psutil.cpu_percent()
        total_ram = psutil.virtual_memory().percent
        total_servers = 0
        active_nodes = 0

        for u in users:
            srvs = db.execute("SELECT * FROM servers WHERE user_id=?", (u["id"],)).fetchall()
            active_srvs = sum(1 for s in srvs if is_server_online(s["folder"], s["pid"]))
            total_servers += len(srvs)
            active_nodes += active_srvs
            user_list.append({
                "id": u["id"],
                "fname": u["fname"],
                "lname": u["lname"],
                "username": u["username"],
                "email": u["email"],
                "password": u["password"],
                "srv_count": len(srvs),
                "active_srvs": active_srvs,
                "status": u["status"],
                "role": u["role"],
                "server_limit": u["server_limit"],
                "notifications": u["notifications"] or "",
            })
        db.close()
        return jsonify({
            "users": user_list,
            "total_servers": total_servers,
            "active_nodes": active_nodes,
            "maintenance_mode": bool(maint_row and int(maint_row["maintenance_mode"] or 0) == 1),
            "sys_cpu": f"{total_cpu}%",
            "sys_ram": f"{total_ram}%",
        })

    @app.route("/admin/all-servers")
    def admin_all_servers():
        if not session.get("admin_logged"):
            return jsonify({"servers": []}), 401
        db = get_db()
        rows = db.execute("""
            SELECT
                s.id AS server_id,
                s.user_id,
                s.name AS server_name,
                s.folder,
                s.status AS db_status,
                s.startup,
                s.pid,
                s.server_status,
                u.fname,
                u.lname,
                u.username,
                u.email,
                u.password,
                u.role AS user_role,
                u.status AS user_status,
                u.server_limit
            FROM servers s
            LEFT JOIN users u ON s.user_id = u.id
            ORDER BY s.id DESC
        """).fetchall()
        db.close()

        result = []
        for r in rows:
            folder = r["folder"]
            pid = r["pid"]
            online = is_server_online(folder, pid)
            uptime = (
                get_precise_uptime(start_times.get(folder))
                if online and folder in start_times
                else ("Online" if online else "Offline")
            )
            cpu, ram = "0%", "0MB"
            if online:
                try:
                    p_pid = running_procs[folder].pid if folder in running_procs else pid
                    proc = psutil.Process(p_pid)
                    cpu = f"{proc.cpu_percent(interval=None)}%"
                    ram = f"{proc.memory_info().rss / (1024 * 1024):.1f}MB"
                except Exception:
                    pass

            owner_name = f"{r['fname'] or ''} {r['lname'] or ''}".strip() or "Unknown User"
            result.append({
                "server_id": r["server_id"],
                "user_id": r["user_id"],
                "name": r["server_name"],
                "folder": folder,
                "startup": r["startup"] or "main.py",
                "pid": pid,
                "status": r["server_status"] or "active",
                "online": online,
                "uptime": uptime,
                "cpu": cpu,
                "ram": ram,
                "owner_name": owner_name,
                "username": r["username"] or "-",
                "email": r["email"] or "-",
                "password": r["password"] or "-",
                "user_role": r["user_role"] or "free",
                "user_status": r["user_status"] or "active",
                "server_limit": r["server_limit"] if r["server_limit"] is not None else 1,
            })
        return jsonify({"servers": result})

    @app.route("/admin/user/update", methods=["POST"])
    def update_user():
        if not session.get("admin_logged"):
            return jsonify({"status": "error"}), 401
        d = request.json or {}
        db = get_db()
        email = (d.get("email") or "").strip().lower()
        uid = d.get("user_id")

        if email:
            existing = db.execute("SELECT id, role, status, server_limit FROM users WHERE LOWER(email)=?", (email,)).fetchone()
        else:
            existing = db.execute("SELECT id, role, status, server_limit FROM users WHERE id=?", (uid,)).fetchone()

        if not existing:
            db.close()
            return jsonify({"status": "error", "msg": "User not found!"}), 404

        new_limit = (
            int(d["limit"])
            if "limit" in d and d["limit"] is not None and str(d["limit"]).strip() != ""
            else existing["server_limit"]
        )
        new_role = d.get("role", existing["role"])
        new_status = d.get("status", existing["status"])

        db.execute(
            "UPDATE users SET role=?, status=?, server_limit=? WHERE id=?",
            (new_role, new_status, new_limit, existing["id"]),
        )
        db.commit()
        db.close()
        return jsonify({"status": "success", "msg": f"Updated limit to {new_limit}"})

    @app.route("/admin/maintenance", methods=["POST"])
    def toggle_maintenance():
        if not session.get("admin_logged"):
            return jsonify({"status": "error"}), 401
        d = request.get_json(silent=True) or {}
        raw_val = d.get("enabled")
        if isinstance(raw_val, str):
            enabled = 1 if raw_val.strip().lower() in ("1", "true", "on", "yes") else 0
        else:
            enabled = 1 if bool(raw_val) else 0

        db = get_db()
        db.execute("UPDATE admin_settings SET maintenance_mode=? WHERE id=1", (enabled,))
        db.commit()
        row = db.execute("SELECT maintenance_mode FROM admin_settings WHERE id=1").fetchone()
        db.close()
        actual = bool(row and int(row["maintenance_mode"] or 0) == 1)
        return jsonify({"status": "success", "maintenance_mode": actual})

    @app.route("/admin/login-as/<int:uid>")
    def login_as(uid):
        if not session.get("admin_logged"):
            return redirect(url_for("admin_login"))
        session["user_id"] = uid
        return redirect(url_for("dashboard"))

    @app.route("/admin/manage-user/<int:uid>")
    def admin_manage_user_servers(uid):
        if not session.get("admin_logged"):
            return redirect(url_for("admin_login"))
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        rows = db.execute("SELECT * FROM servers WHERE user_id=?", (uid,)).fetchall()
        db.close()
        servers = [
            {
                "id": r["id"],
                "name": r["name"],
                "folder": r["folder"],
                "online": is_server_online(r["folder"], r["pid"]),
                "status": r["server_status"],
            }
            for r in rows
        ]
        return render_page("web/admin_manage_user.html", user=user, servers=servers)

    @app.route("/admin/suspend-server/<int:sid>", methods=["POST"])
    def admin_suspend_server(sid):
        if not session.get("admin_logged"):
            return jsonify({"status": "error"}), 401
        status = (request.json or {}).get("status")
        db = get_db()
        db.execute("UPDATE servers SET server_status=? WHERE id=?", (status, sid))
        db.commit()
        db.close()
        return jsonify({"status": "success"})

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
        db.close()
        return jsonify({"status": "error", "msg": "Server not found"})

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

    @app.route("/admin/tickets")
    def admin_tickets():
        if not session.get("admin_logged"):
            return jsonify({"tickets": []}), 401
        db = get_db()
        rows = db.execute("SELECT * FROM tickets ORDER BY id DESC").fetchall()
        db.close()
        return jsonify({"tickets": [dict(r) for r in rows]})

    @app.route("/admin/files/<folder>")
    def admin_browse_files(folder):
        if not session.get("admin_logged"):
            return redirect(url_for("admin_login"))
        return render_page("web/dashboard.html", user={"fname": "Admin"}, is_admin_view=True, admin_folder=folder)

    @app.route("/files/list/<folder>")
    def flist(folder):
        if not can_access_folder(folder):
            return jsonify([]), 403
        sub_path = request.args.get("path", "")
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        full_path = os.path.join(inst_root, sub_path)
        if not is_safe_path(inst_root, full_path) or not os.path.exists(full_path):
            return jsonify([])
        return jsonify([
            {
                "name": f,
                "is_dir": os.path.isdir(os.path.join(full_path, f)),
                "is_zip": f.lower().endswith(".zip"),
                "rel_path": os.path.join(sub_path, f),
            }
            for f in sorted(os.listdir(full_path))
            if f != "console.log"
        ])

    @app.route("/files/read/<folder>")
    @app.route("/files/content/<folder>/<name>")
    def fcontent(folder, name=None):
        if not can_access_folder(folder):
            return jsonify({"content": "Access Denied"}), 403
        file_name = name or request.args.get("name", "")
        sub_path = request.args.get("path", "")
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        p = os.path.join(inst_root, sub_path, file_name)
        if not is_safe_path(inst_root, p) or not os.path.isfile(p):
            return jsonify({"content": "Access Denied"}), 403
        try:
            with open(p, "r", encoding="utf-8", errors="ignore") as f:
                return jsonify({"content": f.read()})
        except Exception:
            return jsonify({"content": "Error reading file"})

    @app.route("/files/save/<folder>", methods=["POST"])
    @app.route("/files/save/<folder>/<name>", methods=["POST"])
    def fsave(folder, name=None):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        d = request.json or {}
        file_name = name or d.get("name", "")
        sub_path = d.get("path", request.args.get("path", ""))
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        p = os.path.join(inst_root, sub_path, file_name)
        if not is_safe_path(inst_root, p) or os.path.basename(p) == "console.log":
            return jsonify({"status": "error"}), 403
        try:
            with open(p, "w", encoding="utf-8") as f:
                f.write(d.get("content", ""))
            return jsonify({"status": "saved"})
        except Exception:
            return jsonify({"status": "error"})

    @app.route("/files/delete-bulk/<folder>", methods=["POST"])
    def delete_bulk(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        d = request.json or {}
        sub_path, names = d.get("path", ""), d.get("names", [])
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        base = os.path.join(inst_root, sub_path)
        if not is_safe_path(inst_root, base):
            return jsonify({"status": "error"}), 403
        if not names and os.path.exists(base):
            names = [f for f in os.listdir(base) if f != "console.log"]
        for name in names:
            if not name or name == "console.log":
                continue
            p = os.path.join(base, name)
            if not is_safe_path(inst_root, p) or os.path.realpath(p) == os.path.realpath(inst_root):
                continue
            try:
                if os.path.isdir(p):
                    shutil.rmtree(p)
                elif os.path.exists(p):
                    os.remove(p)
            except Exception:
                pass
        return jsonify({"status": "ok"})

    @app.route("/files/create-file/<folder>", methods=["POST"])
    def create_file(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        d = request.json or {}
        clean_name = secure_filename(d.get("name") or "")
        if not clean_name:
            return jsonify({"status": "error"}), 400
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        p = os.path.join(inst_root, d.get("path", ""), clean_name)
        if not is_safe_path(inst_root, p):
            return jsonify({"status": "error"}), 403
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write("")
        return jsonify({"status": "success"})

    @app.route("/files/create-folder/<folder>", methods=["POST"])
    def create_folder(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        d = request.json or {}
        clean_name = secure_filename(d.get("name") or "")
        if not clean_name:
            return jsonify({"status": "error"}), 400
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        p = os.path.join(inst_root, d.get("path", ""), clean_name)
        if not is_safe_path(inst_root, p):
            return jsonify({"status": "error"}), 403
        os.makedirs(p, exist_ok=True)
        return jsonify({"status": "success"})

    @app.route("/files/upload/<folder>", methods=["POST"])
    def upload_file(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        sub_path = request.form.get("path", "")
        file = request.files.get("file")
        if not file or not file.filename:
            return jsonify({"status": "error"}), 400
        clean_name = secure_filename(file.filename)
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        dest = os.path.join(inst_root, sub_path)
        target = os.path.join(dest, clean_name)
        if not is_safe_path(inst_root, target):
            return jsonify({"status": "error"}), 403
        os.makedirs(dest, exist_ok=True)
        file.save(target)
        return jsonify({"status": "success"})

    @app.route("/files/rename/<folder>", methods=["POST"])
    def rename_file(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        d = request.json or {}
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        base = os.path.join(inst_root, d.get("path", ""))
        old_p = os.path.join(base, secure_filename(d.get("old") or ""))
        new_p = os.path.join(base, secure_filename(d.get("new") or ""))
        if not is_safe_path(inst_root, old_p) or not is_safe_path(inst_root, new_p):
            return jsonify({"status": "error"}), 403
        if os.path.exists(old_p):
            os.rename(old_p, new_p)
        return jsonify({"status": "success"})

    @app.route("/files/download/<folder>/<name>")
    def download_file(folder, name):
        if not can_access_folder(folder):
            return "Access Denied", 403
        sub_path = request.args.get("path", "")
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        p = os.path.join(inst_root, sub_path, secure_filename(name))
        if not is_safe_path(inst_root, p) or not os.path.isfile(p):
            return "Access Denied", 403
        return send_file(p, as_attachment=True)

    @app.route("/files/unzip/<folder>", methods=["POST"])
    def unzip_file(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error"}), 403
        d = request.json or {}
        zip_name = secure_filename(d.get("name") or "")
        sub_path = d.get("path", "")
        inst_root = os.path.join(app.config["BASE_STORAGE"], folder)
        base = os.path.join(inst_root, sub_path)
        zip_path = os.path.join(base, zip_name)
        if not is_safe_path(inst_root, zip_path) or not os.path.exists(zip_path) or not zipfile.is_zipfile(zip_path):
            return jsonify({"status": "error", "msg": "Invalid zip file"})
        try:
            with zipfile.ZipFile(zip_path, "r") as z:
                for member in z.namelist():
                    out_p = os.path.join(base, member)
                    if not is_safe_path(inst_root, out_p):
                        return jsonify({"status": "error", "msg": "Unsafe zip path blocked"})
                z.extractall(base)
            return jsonify({"status": "success"})
        except Exception as e:
            return jsonify({"status": "error", "msg": str(e)})

    @app.route("/server/command/<folder>", methods=["POST"])
    def server_command(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error", "msg": "Unauthorized"}), 403
        d = request.json or {}
        cmd = (d.get("command") or "").strip()
        path = os.path.join(app.config["BASE_STORAGE"], folder)
        os.makedirs(path, exist_ok=True)
        log_file_path = os.path.join(path, "console.log")
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if is_blocked_command(cmd):
            with open(log_file_path, "a") as f_log:
                f_log.write(f"\n[{now}] 🛡️ Blocked unsafe command: {cmd}\n")
            return jsonify({"status": "blocked", "msg": "Command blocked for security"})

        try:
            args = shlex.split(cmd)
        except Exception:
            return jsonify({"status": "error", "msg": "Invalid command syntax"})

        if not args or args[0] not in ("pip", "ls", "pwd", "echo", "python3"):
            with open(log_file_path, "a") as f_log:
                f_log.write(f"\n[{now}] 🛡️ Command not allowed: {cmd}\n")
            return jsonify({"status": "blocked", "msg": "Only safe commands (pip, ls, pwd, echo, python3) allowed"})

        if any(a.startswith("/") or ".." in a for a in args[1:]):
            return jsonify({"status": "blocked", "msg": "Unsafe path argument blocked"})

        with open(log_file_path, "a") as f_log:
            f_log.write(f"\n[{now}] $ {cmd}\n")
            f_log.flush()
            subprocess.Popen(args, cwd=path, stdout=f_log, stderr=f_log)
        return jsonify({"status": "ok"})

    @app.route("/server/action/<folder>/<act>", methods=["POST"])
    def server_action(folder, act):
        if not can_access_folder(folder):
            return jsonify({"status": "error", "msg": "Unauthorized"}), 403
        db = get_db()
        srv_data = db.execute("SELECT server_status, pid, startup FROM servers WHERE folder=?", (folder,)).fetchone()
        if srv_data and srv_data["server_status"] == "suspended" and not session.get("admin_logged"):
            db.close()
            return jsonify({"status": "error", "msg": "This server is suspended by Admin."})

        path = os.path.join(app.config["BASE_STORAGE"], folder)
        os.makedirs(path, exist_ok=True)
        log_file_path = os.path.join(path, "console.log")
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if act in ["start", "restart"]:
            old_pid = srv_data["pid"] if srv_data else None
            if folder in running_procs or (old_pid and psutil.pid_exists(old_pid)):
                try:
                    t_pid = running_procs[folder].pid if folder in running_procs else old_pid
                    os.killpg(os.getpgid(t_pid), signal.SIGKILL)
                except Exception:
                    pass
            startup_file = secure_filename(srv_data["startup"] if srv_data and srv_data["startup"] else "main.py") or "main.py"
            with open(log_file_path, "a") as f_log:
                f_log.write(f"\n[{now}] 🚀 Instance {act.upper()}ED Successfully\n")
                f_log.flush()
                proc = subprocess.Popen(
                    ["python3", startup_file], cwd=path, stdout=f_log, stderr=f_log, preexec_fn=os.setsid
                )
            running_procs[folder], start_times[folder] = proc, time.time()
            db.execute("UPDATE servers SET pid=? WHERE folder=?", (proc.pid, folder))
            db.commit()
            db.close()
            return jsonify({"status": "started"})

        if act == "stop":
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
            with open(log_file_path, "a") as f:
                f.write(f"\n[{now}] 🛑 Instance STOPPED\n")
            return jsonify({"status": "stopped"})

        db.close()
        return jsonify({"status": "ok"})

    @app.route("/server/log/<folder>")
    def server_log(folder):
        if not can_access_folder(folder):
            return jsonify({"log": "Access denied", "online": False, "uptime": "Offline"}), 403
        db = get_db()
        row = db.execute("SELECT pid FROM servers WHERE folder=?", (folder,)).fetchone()
        db.close()
        saved_pid = row["pid"] if row else None
        online = is_server_online(folder, saved_pid)
        uptime = (
            get_precise_uptime(start_times.get(folder))
            if online and folder in start_times
            else ("Online" if online else "Offline")
        )
        path = os.path.join(app.config["BASE_STORAGE"], folder, "console.log")
        log_text = "Waiting for logs..."
        if os.path.exists(path):
            with open(path, "r", errors="ignore") as f:
                log_text = f.read()[-5000:]
        return jsonify({"log": log_text, "online": online, "uptime": uptime})

    @app.route("/server/delete/<folder>", methods=["POST"])
    def delete_server(folder):
        if not can_access_folder(folder):
            return jsonify({"status": "error", "msg": "Unauthorized"}), 403
        db = get_db()
        srv_data = db.execute("SELECT server_status, pid FROM servers WHERE folder=?", (folder,)).fetchone()
        if not srv_data:
            db.close()
            return jsonify({"status": "error", "msg": "Server not found"}), 404
        if srv_data["server_status"] == "suspended" and not session.get("admin_logged"):
            db.close()
            return jsonify({"status": "error", "msg": "Suspended servers cannot be deleted!"})

        t_pid = running_procs[folder].pid if folder in running_procs else srv_data["pid"]
        if t_pid:
            try:
                os.killpg(os.getpgid(t_pid), signal.SIGKILL)
            except Exception:
                pass
        if folder in running_procs:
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
        srvs = []
        for r in rows:
            f, saved_pid = r["folder"], r["pid"]
            online = is_server_online(f, saved_pid)
            uptime = (
                get_precise_uptime(start_times.get(f))
                if online and f in start_times
                else ("Online" if online else "Offline")
            )
            cpu, ram = "0%", "0MB"
            if online:
                try:
                    p_pid = running_procs[f].pid if f in running_procs else saved_pid
                    process = psutil.Process(p_pid)
                    cpu, ram = (
                        f"{process.cpu_percent(interval=None)}%",
                        f"{process.memory_info().rss / (1024 * 1024):.1f}MB",
                    )
                except Exception:
                    pass
            srvs.append({
                "name": r["name"],
                "folder": f,
                "online": online,
                "startup": r["startup"],
                "uptime": uptime,
                "cpu": cpu,
                "ram": ram,
                "status": r["server_status"],
            })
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
            return jsonify({"status": "error", "msg": f"Limit Reached ({count}/{user['server_limit']}). Ask RDX KING admin to increase via Gmail."})
        name = (request.json or {}).get("name") or "server"
        safe_base = secure_filename(name).lower() or "srv"
        folder = safe_base + "_" + str(int(time.time()))
        db.execute(
            "INSERT INTO servers (user_id, name, folder, status, startup) VALUES (?,?,?,?,?)",
            (session["user_id"], name, folder, "Offline", "main.py"),
        )
        db.commit()
        db.close()
        os.makedirs(os.path.join(app.config["BASE_STORAGE"], folder), exist_ok=True)
        return jsonify({"status": "success"})

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 3000))
    socketio.run(app, host="0.0.0.0", port=port, allow_unsafe_werkzeug=True)
