const { spawn } = require('child_process');
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');
const http = require('http');

const PYTHON_PATH = 'D:\\Develop\\Anaconda\\envs\\cho_vui\\python.exe';
const ROOT_DIR = path.resolve(__dirname, '../..');
const BACKEND_DIR = path.join(ROOT_DIR, 'backend');
const FRONTEND_DIR = path.join(ROOT_DIR, 'frontend');
const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';

function checkUrl(url, timeoutMs = 1500) {
  return new Promise((resolve) => {
    const req = http.get(url, { timeout: timeoutMs }, (res) => {
      resolve(res.statusCode >= 200 && res.statusCode < 400);
    });
    req.on('error', () => resolve(false));
    req.on('timeout', () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function waitForServer(url, name, maxRetries = 50) {
  for (let i = 0; i < maxRetries; i++) {
    const ok = await checkUrl(url);
    if (ok) return true;
    await new Promise((r) => setTimeout(r, 800));
  }
  throw new Error(`Timeout chờ ${name} tại ${url}`);
}

async function main() {
  console.log('🚀 Khởi động Backend & Frontend để kiểm tra Agenda...');
  const backend = spawn(PYTHON_PATH, ['-m', 'uvicorn', 'main:app', '--host', '127.0.0.1', '--port', '8000'], {
    cwd: BACKEND_DIR,
    stdio: 'ignore',
  });

  const frontend = spawn('cmd.exe', ['/c', 'npx', 'vite', '--host', '127.0.0.1', '--port', '5173'], {
    cwd: FRONTEND_DIR,
    stdio: 'ignore',
  });

  const cleanup = () => {
    try { backend.kill(); } catch {}
    try { frontend.kill(); } catch {}
  };

  try {
    await waitForServer('http://127.0.0.1:8000/health', 'Backend');
    await waitForServer('http://127.0.0.1:5173/', 'Frontend');

    console.log('🌐 Mở Playwright Chrome...');
    const browser = await chromium.launch({
      headless: true,
      executablePath: CHROME_PATH,
      args: ['--no-sandbox', '--disable-setuid-sandbox']
    });

    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto('http://127.0.0.1:5173/projects/C2025-08/workspace', { waitUntil: 'networkidle' });

    console.log('🔍 Click nút "Lịch làm việc"...');
    const agendaBtn = await page.waitForSelector('button:has-text("Lịch làm việc")', { timeout: 10000 });
    await agendaBtn.click();

    await page.waitForSelector('text=Lịch làm việc dự án (Agenda)', { timeout: 5000 });
    await page.waitForTimeout(1000);

    // Đọc số ca và giờ
    const headerInfo = await page.locator('text=Lịch làm việc dự án (Agenda)').first().locator('..').textContent();
    console.log('📌 Header Info:', headerInfo.trim());

    // Đọc thông tin các ngày
    const days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'];
    for (const d of days) {
      const dayLocator = page.locator(`text=${d}`).first().locator('..');
      const text = await dayLocator.textContent();
      console.log(`📅 ${d.toUpperCase()}:`, text.replace(/\s+/g, ' ').trim());
    }

    const diagDir = path.resolve(ROOT_DIR, 'docs/_diag');
    if (!fs.existsSync(diagDir)) fs.mkdirSync(diagDir, { recursive: true });
    await page.screenshot({ path: path.join(diagDir, 'agenda_fixed_test.png') });
    console.log('📸 Đã lưu ảnh chụp chẩn đoán vào docs/_diag/agenda_fixed_test.png');

    await browser.close();
  } finally {
    cleanup();
  }
}

main().catch(err => {
  console.error('❌ Lỗi:', err);
  process.exit(1);
});

