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
  console.log('🚀 Khởi động Backend & Frontend để kiểm tra H5 Modal Width trên màn 1366x768...');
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

    console.log('🌐 Mở Playwright Chrome tại độ phân giải 1366 x 768...');
    const browser = await chromium.launch({
      headless: true,
      executablePath: CHROME_PATH,
      args: ['--no-sandbox', '--disable-setuid-sandbox']
    });

    const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });
    await page.goto('http://127.0.0.1:5173/projects/C2025-08/workspace', { waitUntil: 'networkidle' });

    console.log('🔍 Chuyển sang tab "3. Digital Twin & Đồ thị DAG"...');
    const tabBtn = await page.waitForSelector('button:has-text("3. Digital Twin & Đồ thị DAG")', { timeout: 10000 });
    await tabBtn.click();
    await page.waitForTimeout(1500);

    // Mở TaskFormModal
    console.log('✏️ Mở TaskFormModal từ Task Table...');
    const editBtn = page.locator('table tbody tr').first().locator('button[title*="Sửa"]');
    await editBtn.click();
    await page.waitForSelector('text=Basic & Schedule', { timeout: 5000 });

    // 1. Kiểm tra kích thước và class của modal dialog
    const modalDialog = page.locator('div[role="dialog"] > div.relative');
    const modalBox = await modalDialog.boundingBox();
    console.log(`📐 Kích thước Modal trên màn 1366px: Rộng ${modalBox.width.toFixed(0)}px, Cao ${modalBox.height.toFixed(0)}px`);
    if (modalBox.width < 1000) {
      throw new Error(`Lỗi H5: Chiều rộng modal ${modalBox.width}px nhỏ hơn 1000px! Chưa đạt max-w-6xl.`);
    }
    console.log('✅ Modal đạt chuẩn kích thước mở rộng max-w-6xl (~1152px)!');

    // 2. Kiểm tra không có thanh cuộn ngang (scrollWidth <= clientWidth)
    const hasHorizontalOverflow = await page.evaluate(() => {
      const modalBody = document.querySelector('div[role="dialog"] .overflow-y-auto');
      if (!modalBody) return false;
      return modalBody.scrollWidth > modalBody.clientWidth;
    });
    console.log(`🔍 Kiểm tra tràn ngang tab Basic: ${hasHorizontalOverflow ? 'Có tràn!' : 'Hoàn toàn không tràn ngang'}`);
    if (hasHorizontalOverflow) {
      throw new Error('Lỗi H5: Phát hiện thanh cuộn ngang trong nội dung modal!');
    }

    // 3. Chuyển sang tab Resources & Logic (tab phức tạp nhất với bảng tài nguyên & quan hệ)
    console.log('🛠️ Kiểm tra tab "Resources & Logic"...');
    await page.locator('button:has-text("Resources & Logic")').click();
    await page.waitForTimeout(600);

    const overflowDetails = await page.evaluate(() => {
      const modalBody = document.querySelector('div[role="dialog"] .overflow-y-auto');
      if (!modalBody) return { hasOverflow: false, elements: [] };
      const bodyWidth = modalBody.clientWidth;
      const elements = [];
      modalBody.querySelectorAll('*').forEach((el) => {
        if (el.scrollWidth > bodyWidth) {
          elements.push({
            tag: el.tagName,
            class: el.className,
            scrollWidth: el.scrollWidth,
            bodyWidth,
          });
        }
      });
      return {
        hasOverflow: modalBody.scrollWidth > bodyWidth,
        elements: elements.slice(0, 5),
      };
    });
    console.log(`🔍 Chi tiết tràn ngang tab Resources:`, JSON.stringify(overflowDetails, null, 2));
    if (overflowDetails.hasOverflow) {
      throw new Error('Lỗi H5: Tab Resources bị tràn ngang!');
    }
    console.log('✅ Tab Resources & Logic hiển thị thoáng đãng, vừa khít khung nhìn 1366px!');

    // 4. Chuyển sang tab Direct Resource Cost
    console.log('💰 Kiểm tra tab "Direct Resource Cost"...');
    await page.locator('button:has-text("Direct Resource Cost")').click();
    await page.waitForTimeout(400);

    const diagDir = path.resolve(ROOT_DIR, 'docs/_diag');
    if (!fs.existsSync(diagDir)) fs.mkdirSync(diagDir, { recursive: true });
    await page.screenshot({ path: path.join(diagDir, 'h5_modal_1366px.png') });
    console.log('📸 Đã lưu ảnh chụp kiểm chứng vào docs/_diag/h5_modal_1366px.png');

    await browser.close();
    console.log('🎉 TOÀN BỘ KIỂM THỬ H5 THÀNH CÔNG RỰC RỠ!');
  } finally {
    cleanup();
  }
}

main().catch(err => {
  console.error('❌ Lỗi:', err);
  process.exit(1);
});
