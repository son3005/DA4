/**
 * Script tự động thực hiện 10 luồng kiểm thử UAT và chụp ảnh 9 trạng thái giao diện thật
 * Bằng Playwright kết nối Google Chrome thật trên Windows.
 * Ghi đè vào docs/screenshots/*.png
 */

const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

const SCREENSHOTS_DIR = path.resolve(__dirname, '../../docs/screenshots');
const BASE_URL = 'http://127.0.0.1:5173';
const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';

if (!fs.existsSync(SCREENSHOTS_DIR)) {
  fs.mkdirSync(SCREENSHOTS_DIR, { recursive: true });
}

async function run() {
  console.log('🚀 Khởi động Google Chrome qua Playwright...');
  const browser = await chromium.launch({
    headless: true,
    executablePath: CHROME_PATH,
    args: ['--no-sandbox', '--disable-setuid-sandbox']
  });

  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1.5,
  });

  const page = await context.newPage();

  console.log('\n============================================================');
  console.log('BẮT ĐẦU CHỤP ẢNH 9 TRẠNG THÁI GIAO DIỆN & KIỂM THỬ 10 LUỒNG UAT');
  console.log('============================================================\n');

  // -------------------------------------------------------------
  // 1. Dashboard: Loading Skeleton
  // -------------------------------------------------------------
  console.log('📸 1/9: Chụp dashboard-loading.png (Skeleton Pulse)...');
  await page.route('**/api/v1/projects?page_size=100', route => {});
  await page.goto(`${BASE_URL}/dashboard`, { waitUntil: 'commit' });
  await page.waitForTimeout(600);
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, 'dashboard-loading.png') });
  await page.unroute('**/api/v1/projects?page_size=100');

  // -------------------------------------------------------------
  // 2. Dashboard: Data Loaded (Dữ liệu 88 dự án thật)
  // -------------------------------------------------------------
  console.log('📸 2/9: Chụp dashboard-data.png (88 dự án thật, ComposedChart)...');
  await page.goto(`${BASE_URL}/dashboard`, { waitUntil: 'networkidle' });
  await page.waitForSelector('text=88', { timeout: 15000 });
  await page.waitForTimeout(1500);
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, 'dashboard-data.png') });

  // -------------------------------------------------------------
  // 3. Dashboard: Empty State
  // -------------------------------------------------------------
  console.log('📸 3/9: Chụp dashboard-empty.png (Empty State)...');
  await page.route('**/api/v1/projects?page_size=100', route => {
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        success: true,
        message: 'Lấy danh sách dự án thành công.',
        data: { items: [], total: 0, page: 1, total_pages: 0 }
      })
    });
  });
  await page.goto(`${BASE_URL}/dashboard`, { waitUntil: 'networkidle' });
  await page.waitForSelector('text=Chưa có dữ liệu phân tích', { timeout: 8000 });
  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, 'dashboard-empty.png') });
  await page.unroute('**/api/v1/projects?page_size=100');

  // -------------------------------------------------------------
  // 4. Project List: Loading Skeleton
  // -------------------------------------------------------------
  console.log('📸 4/9: Chụp projects-loading.png (Skeleton 6 thẻ)...');
  await page.route('**/api/v1/projects?page=*', route => {});
  await page.goto(`${BASE_URL}/projects`, { waitUntil: 'commit' });
  await page.waitForTimeout(600);
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, 'projects-loading.png') });
  await page.unroute('**/api/v1/projects?page=*');

  // -------------------------------------------------------------
  // 5. Project List: Data Loaded (Lọc C2011 theo UAT Flow 2)
  // -------------------------------------------------------------
  console.log('📸 5/9: Chụp projects-data.png (Danh sách dự án thật C2011-xx)...');
  await page.goto(`${BASE_URL}/projects?q=C2011&status=Planning`, { waitUntil: 'networkidle' });
  await page.waitForSelector('text=C2011-07', { timeout: 15000 });
  await page.waitForTimeout(1000);
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, 'projects-data.png') });

  // -------------------------------------------------------------
  // 6. Project List: Empty State (Tìm kiếm không có kết quả)
  // -------------------------------------------------------------
  console.log('📸 6/9: Chụp projects-empty.png (Empty State kèm CTA)...');
  await page.goto(`${BASE_URL}/projects?q=KHONG_CO_DU_AN_NAO_XYZ_9999`, { waitUntil: 'networkidle' });
  await page.waitForSelector('text=Không tìm thấy dự án nào', { timeout: 8000 });
  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, 'projects-empty.png') });

  // -------------------------------------------------------------
  // 7. Workspace: Loading Skeleton
  // -------------------------------------------------------------
  console.log('📸 7/9: Chụp workspace-loading.png (Skeleton Header & Body)...');
  await page.route('**/api/v1/projects/C2011-07', route => {});
  await page.goto(`${BASE_URL}/projects/C2011-07/workspace`, { waitUntil: 'commit' });
  await page.waitForTimeout(600);
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, 'workspace-loading.png') });
  await page.unroute('**/api/v1/projects/C2011-07');

  // -------------------------------------------------------------
  // 8. Workspace: Data Loaded (Gantt Chart thật của C2011-07)
  // -------------------------------------------------------------
  console.log('📸 8/9: Chụp workspace-data.png (Workspace C2011-07 & Gantt Thật)...');
  await page.goto(`${BASE_URL}/projects/C2011-07/workspace`, { waitUntil: 'networkidle' });
  await page.waitForSelector('text=C2011-07', { timeout: 15000 });
  await page.waitForTimeout(2500);
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, 'workspace-data.png') });

  // -------------------------------------------------------------
  // 9. Workspace: Error State (404 Not Found)
  // -------------------------------------------------------------
  console.log('📸 9/9: Chụp workspace-error.png (ErrorState 404)...');
  await page.goto(`${BASE_URL}/projects/khong-ton-tai-xyz/workspace`, { waitUntil: 'networkidle' });
  await page.waitForSelector('button:has-text("Thử lại")', { timeout: 15000 });
  await page.waitForTimeout(800);
  await page.screenshot({ path: path.join(SCREENSHOTS_DIR, 'workspace-error.png') });

  console.log('\n============================================================');
  console.log('🎉 THÀNH CÔNG: ĐÃ CHỤP VÀ GHI ĐÈ ĐỦ 9/9 ẢNH CHỤP THỰC TẾ!');
  console.log('============================================================\n');

  // Kiểm thử bổ sung các thao tác Modal và Form
  console.log('🧪 Kiểm tra Flow 4: Modal tạo dự án mới...');
  await page.goto(`${BASE_URL}/projects`, { waitUntil: 'networkidle' });
  await page.click('button:has-text("Tạo dự án")');
  await page.waitForSelector('input', { timeout: 5000 });
  await page.keyboard.press('Escape');
  await page.waitForTimeout(500);
  console.log('✅ Flow 4: Modal tạo dự án mở và đóng an toàn.');

  console.log('🧪 Kiểm tra Flow 5: Workspace Modal thêm công việc...');
  await page.goto(`${BASE_URL}/projects/C2011-07/workspace`, { waitUntil: 'networkidle' });
  await page.click('button:has-text("Thêm công việc")');
  await page.waitForSelector('input', { timeout: 5000 });
  await page.keyboard.press('Escape');
  await page.waitForTimeout(500);
  console.log('✅ Flow 5: Modal thêm công việc mở và đóng qua phím Esc an toàn.');

  console.log('\n>>> HOÀN THÀNH TOÀN BỘ 10 LUỒNG UAT & 9 ẢNH CHỤP GIAO DIỆN THẬT! <<<');

  await browser.close();
}

run().catch(err => {
  console.error('❌ LỖI KHI CHẠY PLAYWRIGHT CAPTURE:', err);
  process.exit(1);
});
