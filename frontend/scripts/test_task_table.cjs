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
  console.log('🚀 Khởi động Backend & Frontend để kiểm tra H2 Task Table...');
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

    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
    await page.goto('http://127.0.0.1:5173/projects/C2025-08/workspace', { waitUntil: 'networkidle' });

    console.log('🔍 Chuyển sang tab "3. Digital Twin & Đồ thị DAG" (Assignment)...');
    const tabBtn = await page.waitForSelector('button:has-text("3. Digital Twin & Đồ thị DAG")', { timeout: 10000 });
    await tabBtn.click();
    await page.waitForTimeout(1500);

    // Tìm bảng danh mục công việc
    console.log('📋 Kiểm tra tiêu đề Task Table...');
    const tableHeader = await page.waitForSelector('text=Bảng danh mục công việc (WBS Task List)', { timeout: 10000 });
    await tableHeader.scrollIntoViewIfNeeded();

    const badgeText = await page.locator('text=Hiển thị').filter({ hasText: 'công việc' }).first().textContent();
    console.log('📌 Badge thống kê:', badgeText?.trim());

    // Đếm số dòng trên trang hiện tại
    const rows = await page.locator('table tbody tr').count();
    console.log(`📊 Số dòng hiển thị trang đầu tiên: ${rows} dòng`);

    // In thông tin 3 task đầu tiên
    for (let i = 0; i < Math.min(3, rows); i++) {
      const row = page.locator('table tbody tr').nth(i);
      const text = await row.textContent();
      console.log(`   Task [${i + 1}]:`, text?.replace(/\s+/g, ' ').trim());
    }

    // Thử click nút Sửa của task đầu tiên
    console.log('✏️ Thử click nút Sửa task đầu tiên...');
    const editBtn = page.locator('table tbody tr').first().locator('button[title*="Sửa"]');
    await editBtn.click();

    await page.waitForSelector('text=Basic & Schedule', { timeout: 5000 });
    console.log('✅ TaskFormModal đã mở thành công từ Task Table!');
    await page.waitForTimeout(500);

    const diagDir = path.resolve(ROOT_DIR, 'docs/_diag');
    if (!fs.existsSync(diagDir)) fs.mkdirSync(diagDir, { recursive: true });
    await page.screenshot({ path: path.join(diagDir, 'task_table_fixed.png') });
    console.log('📸 Đã lưu ảnh chụp chẩn đoán vào docs/_diag/task_table_fixed.png');

    await browser.close();
  } finally {
    cleanup();
  }
}

main().catch(err => {
  console.error('❌ Lỗi:', err);
  process.exit(1);
});

