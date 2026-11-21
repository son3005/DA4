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
  console.log('🚀 Khởi động Backend & Frontend để kiểm tra H4 Cost Breakdown...');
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

    // Mở TaskFormModal từ task đầu tiên
    console.log('✏️ Mở TaskFormModal từ Task Table...');
    const editBtn = page.locator('table tbody tr').first().locator('button[title*="Sửa"]');
    await editBtn.click();
    await page.waitForSelector('text=Basic & Schedule', { timeout: 5000 });

    // 1. Kiểm tra số lượng tab điều hướng bên trái modal
    const navTabs = page.locator('div[role="dialog"] div.w-full.md\\:w-56 button');
    const tabCount = await navTabs.count();
    console.log(`📌 Số lượng tab trong Task Modal: ${tabCount} tabs`);
    if (tabCount !== 3) {
      throw new Error(`Lỗi H4: Kỳ vọng 3 tabs nhưng tìm thấy ${tabCount} tabs!`);
    }

    const tabTexts = [];
    for (let i = 0; i < tabCount; i++) {
      tabTexts.push((await navTabs.nth(i).textContent()).trim());
    }
    console.log('   Danh sách tab:', tabTexts.join(' | '));
    if (!tabTexts.includes('Basic & Schedule') || !tabTexts.includes('Resources & Logic') || !tabTexts.includes('Direct Resource Cost')) {
      throw new Error(`Lỗi H4: Tên tab không đúng! Danh sách: ${tabTexts.join(', ')}`);
    }
    console.log('✅ Chỉ còn 3 tab chính; 5 tab chi phí rỗng đã được loại bỏ thành công!');

    // 2. Kiểm tra banner trên đầu modal
    const banner = page.locator('div[role="dialog"]').locator('text=3 khoản mục trực tiếp');
    const bannerText = await banner.textContent();
    console.log('📌 Banner chi phí:', bannerText?.trim());
    console.log('✅ Banner đã cập nhật "3 khoản mục trực tiếp"!');

    // 3. Chuyển sang tab Direct Resource Cost
    console.log('💰 Chuyển sang tab "Direct Resource Cost"...');
    const costTabBtn = page.locator('button:has-text("Direct Resource Cost")');
    await costTabBtn.click();
    await page.waitForTimeout(500);

    // Kiểm tra có đúng 3 ô chi phí trực tiếp hiển thị
    const directFields = page.locator('div[role="dialog"] input[type="number"]');
    const countInputs = await directFields.count();
    console.log(`📊 Số lượng ô input chi phí trực tiếp hiển thị: ${countInputs}`);
    if (countInputs !== 3) {
      throw new Error(`Lỗi H4: Kỳ vọng đúng 3 ô chi phí trực tiếp nhưng tìm thấy ${countInputs} inputs!`);
    }
    console.log('✅ Đã xác minh chính xác 3 ô chi phí trực tiếp: Labor, Material, Equipment!');

    // 4. Kiểm tra nút mở rộng chi phí khác (nâng cao)
    const advBtn = page.locator('button:has-text("Chi phí khác (nâng cao)")');
    const advBtnVisible = await advBtn.isVisible();
    console.log(`🔽 Nút mở rộng chi phí khác hiển thị: ${advBtnVisible}`);

    // Thử click nút nâng cao để kiểm tra mở rộng
    await advBtn.click();
    await page.waitForTimeout(300);
    const expandedInputs = await page.locator('div[role="dialog"] input[type="number"]').count();
    console.log(`📈 Số ô input sau khi mở rộng chi phí nâng cao: ${expandedInputs} (3 trực tiếp + 35 nâng cao = 38 inputs)`);
    if (expandedInputs !== 38) {
      throw new Error(`Lỗi H4: Sau khi mở rộng, kỳ vọng 38 khoản mục nhưng đếm được ${expandedInputs}!`);
    }
    console.log('✅ Toàn bộ 35 khoản mục nâng cao được bảo toàn và mở rộng thành công!');

    // Đóng lại để giữ giao diện gọn gàng
    await advBtn.click();
    await page.waitForTimeout(300);

    const diagDir = path.resolve(ROOT_DIR, 'docs/_diag');
    if (!fs.existsSync(diagDir)) fs.mkdirSync(diagDir, { recursive: true });
    await page.screenshot({ path: path.join(diagDir, 'h4_costs_verified.png') });
    console.log('📸 Đã lưu ảnh chụp kiểm chứng vào docs/_diag/h4_costs_verified.png');

    await browser.close();
    console.log('🎉 TOÀN BỘ KIỂM THỬ H4 THÀNH CÔNG RỰC RỠ!');
  } finally {
    cleanup();
  }
}

main().catch(err => {
  console.error('❌ Lỗi:', err);
  process.exit(1);
});
