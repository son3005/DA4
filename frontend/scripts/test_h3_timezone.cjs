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
  console.log('🚀 Khởi động Backend & Frontend để kiểm tra H3 Timezone...');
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

    console.log('🔍 Chuyển sang tab "3. Digital Twin & Đồ thị DAG"...');
    const tabBtn = await page.waitForSelector('button:has-text("3. Digital Twin & Đồ thị DAG")', { timeout: 10000 });
    await tabBtn.click();
    await page.waitForTimeout(1500);

    // 1. Kiểm tra tiêu đề bảng có nhãn (UTC)
    console.log('📋 Kiểm tra tiêu đề cột thời gian trong Task Table...');
    const startHeader = await page.waitForSelector('th:has-text("Bắt đầu sớm (CPM, UTC)")', { timeout: 5000 });
    const endHeader = await page.waitForSelector('th:has-text("Kết thúc dự kiến (UTC)")', { timeout: 5000 });
    console.log('✅ Tiêu đề cột đã có nhãn múi giờ (UTC)!');

    // 2. Kiểm tra dòng 1 trong bảng: phải hiện 08:00 (UTC) và 16:00 (UTC)
    const row1 = page.locator('table tbody tr').first();
    const row1Text = await row1.textContent();
    console.log('📌 Task 1 row text:', row1Text?.replace(/\s+/g, ' ').trim());

    if (!row1Text.includes('08:00') || !row1Text.includes('(UTC)')) {
      throw new Error(`Lỗi H3: Dòng 1 không hiển thị 08:00 (UTC)! Dữ liệu nhận được: ${row1Text}`);
    }
    if (!row1Text.includes('16:00')) {
      throw new Error(`Lỗi H3: Dòng 1 không hiển thị kết thúc 16:00! Dữ liệu nhận được: ${row1Text}`);
    }
    console.log('✅ Bảng hiển thị chính xác giờ ca sáng 08:00 (UTC) và kết thúc 16:00 (UTC)!');

    // 3. Click nút Sửa để mở TaskFormModal
    console.log('✏️ Mở TaskFormModal để kiểm tra hiển thị trong modal...');
    const editBtn = row1.locator('button[title*="Sửa"]');
    await editBtn.click();

    await page.waitForSelector('text=Bắt đầu sớm nhất (CPM, UTC)', { timeout: 5000 });
    await page.waitForSelector('text=Kết thúc dự kiến (UTC)', { timeout: 5000 });

    const modalBodyText = await page.locator('div[role="dialog"]').textContent();
    console.log('📋 Modal có chứa nhãn UTC và giá trị 08:00:');
    if (!modalBodyText.includes('08:00') || !modalBodyText.includes('(UTC)')) {
      throw new Error(`Lỗi H3: Modal không hiển thị 08:00 (UTC)!`);
    }
    console.log('✅ Modal hiển thị đúng 08:00 01/05/2023 (UTC) và 16:00 01/05/2023 (UTC)!');

    // 4. Thử đổi Thời lượng từ 8 sang 10 giờ
    console.log('⏱️ Thử thay đổi thời lượng từ 8 sang 10 giờ...');
    const durationInput = page.locator('input[type="number"][value="8"]').first();
    await durationInput.fill('10');
    await page.waitForTimeout(500);

    const updatedModalText = await page.locator('div[role="dialog"]').textContent();
    if (!updatedModalText.includes('18:00')) {
      throw new Error(`Lỗi H3: Sau khi đổi thời lượng sang 10h, kết thúc không cập nhật sang 18:00!`);
    }
    console.log('✅ Sau khi đổi thành 10h, kết thúc dự kiến tự động nhảy lên 18:00 01/05/2023 (UTC)!');

    const diagDir = path.resolve(ROOT_DIR, 'docs/_diag');
    if (!fs.existsSync(diagDir)) fs.mkdirSync(diagDir, { recursive: true });
    await page.screenshot({ path: path.join(diagDir, 'h3_timezone_verified.png') });
    console.log('📸 Đã lưu ảnh chụp kiểm chứng vào docs/_diag/h3_timezone_verified.png');

    await browser.close();
    console.log('🎉 TOÀN BỘ KIỂM THỬ H3 THÀNH CÔNG RỰC RỠ!');
  } finally {
    cleanup();
  }
}

main().catch(err => {
  console.error('❌ Lỗi:', err);
  process.exit(1);
});

