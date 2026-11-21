const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

const SCREENSHOT_PATH = path.resolve(__dirname, '../../docs/screenshots/dashboard-data.png');
const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';

async function main() {
  console.log('🚀 Khởi động Chrome kiểm thử Dashboard Bento Grid (1440px)...');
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

  console.log('🌐 Truy cập http://127.0.0.1:5173/dashboard...');
  await page.goto('http://127.0.0.1:5173/dashboard', { waitUntil: 'networkidle' });
  await page.waitForSelector('text=Phân tích danh mục dự án', { timeout: 15000 });
  await page.waitForTimeout(2000);

  console.log('📸 Chụp ảnh Dashboard Bento Grid 1440px...');
  await page.screenshot({ path: SCREENSHOT_PATH });
  console.log('✓ Đã ghi đè ảnh mới:', SCREENSHOT_PATH);

  await browser.close();
  console.log('🎉 Hoàn thành kiểm tra chụp ảnh Dashboard Bento Grid!');
}

main().catch(err => {
  console.error('Lỗi chụp ảnh:', err);
  process.exit(1);
});

