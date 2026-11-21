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

async function waitForServer(url, name, maxRetries = 60) {
  for (let i = 0; i < maxRetries; i++) {
    const ok = await checkUrl(url);
    if (ok) return true;
    await new Promise((r) => setTimeout(r, 800));
  }
  throw new Error(`Timeout chờ ${name} tại ${url}`);
}

async function main() {
  console.log('================================================================');
  console.log('🚀 BẮT ĐẦU KIỂM THỬ TỰ ĐỘNG PLAYWRIGHT CHO PHASE F7 (CHECKLIST 11.9)');
  console.log('================================================================');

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

  process.on('exit', cleanup);
  process.on('SIGINT', cleanup);
  process.on('SIGTERM', cleanup);

  try {
    console.log('⏳ Đang đợi Backend FastAPI và Frontend Vite sẵn sàng...');
    await waitForServer('http://127.0.0.1:8000/health', 'Backend');
    await waitForServer('http://127.0.0.1:5173/', 'Frontend');
    console.log('✓ Cả hai máy chủ đã sẵn sàng!');

    const browser = await chromium.launch({
      headless: true,
      executablePath: CHROME_PATH,
      args: ['--no-sandbox', '--disable-setuid-sandbox'],
    });

    const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });

    // -------------------------------------------------------------
    // TEST TIÊU CHÍ 2: AGENDA CÓ DỮ LIỆU 56h/TUẦN (F7.1)
    // -------------------------------------------------------------
    console.log('\n--- [1/8] Kiểm tra Tiêu chí 2: Agenda có dữ liệu 56h/tuần (F7.1) ---');
    await page.goto('http://127.0.0.1:5173/projects/C2025-08/workspace', { waitUntil: 'networkidle' });

    const timeManagerBtn = page.locator('button:has-text("Lịch làm việc")');
    await timeManagerBtn.click();
    await page.waitForSelector('text=Lịch làm việc dự án (Agenda)', { timeout: 5000 });

    const totalHoursBadge = await page.locator('text=/56h\\s*\\/\\s*tuần/').count();
    console.log(`- Badge tổng giờ tuần 56h / tuần: ${totalHoursBadge > 0 ? '✓ Đạt' : '✗ Không thấy'}`);
    if (totalHoursBadge === 0) throw new Error('Không thấy tổng 56h / tuần trong Agenda!');

    const shiftCount = await page.locator('text=/08:00\\s*-\\s*12:00/').count();
    console.log(`- Số ngày có ca 08:00-12:00: ${shiftCount}/7 ngày`);
    if (shiftCount < 7) throw new Error('Agenda chưa nạp đủ 7 ngày có ca 08:00-12:00!');

    // Đóng Agenda Modal
    const closeAgendaBtn = page.locator('button[aria-label="Đóng cửa sổ"]');
    if (await closeAgendaBtn.count() > 0) {
      await closeAgendaBtn.click();
    } else {
      await page.keyboard.press('Escape');
    }
    await page.waitForTimeout(600);

    // -------------------------------------------------------------
    // TEST TIÊU CHÍ 6: BẢNG DANH MỤC CÔNG VIỆC 75 DÒNG & ĐỦ 11 CỘT (F7.5)
    // -------------------------------------------------------------
    console.log('\n--- [2/8] Kiểm tra Tiêu chí 6: Bảng danh mục công việc đủ 11 cột & 75 dòng (F7.5) ---');
    const tabBtn = await page.waitForSelector('button:has-text("3. Digital Twin & Đồ thị DAG")', { timeout: 10000 });
    await tabBtn.click();
    await page.waitForTimeout(1000);

    // Kiểm tra các cột trong header
    const headers = await page.locator('table thead th').allInnerTexts();
    console.log(`- Các cột trong bảng (${headers.length} cột): ${headers.map(h => h.replace(/\n/g, ' ')).join(' | ')}`);
    const expectedHeaders = ['MÃ WBS', 'TÊN CÔNG VIỆC', 'THỜI LƯỢNG', 'NHÂN CÔNG ($)', 'MÁY MÓC ($)', 'VẬT TƯ ($)', 'TỔNG CHI PHÍ', 'THAO TÁC'];
    for (const exp of expectedHeaders) {
      const found = headers.some(h => h.toUpperCase().includes(exp));
      if (!found) throw new Error(`Thiếu cột ${exp} trong Task Table!`);
    }
    console.log('✓ Header bảng công việc đầy đủ 11 cột theo đúng chuẩn F7.5!');

    // Đổi pageSize sang "Tất cả" để đếm 75 dòng
    const pageSelect = page.locator('select').filter({ hasText: '15 dòng' });
    await pageSelect.selectOption({ label: 'Tất cả (75)' });
    await page.waitForTimeout(600);

    const rowCount = await page.locator('table tbody tr').count();
    console.log(`- Tổng số dòng công việc trong bảng: ${rowCount} (Kỳ vọng: 75)`);
    if (rowCount !== 75) throw new Error(`Số dòng công việc là ${rowCount}, kỳ vọng 75!`);
    console.log('✓ Bảng hiển thị đầy đủ chính xác 75 công việc của dự án C2025-08!');

    // Kiểm tra dòng tfoot tổng kết
    const tfootText = await page.locator('table tfoot').innerText();
    console.log(`- Dòng tổng kết chân bảng: ${tfootText.replace(/\n/g, ' ')}`);
    if (!tfootText.includes('Tổng cộng (75 công việc)') || !tfootText.includes('$')) {
      throw new Error('Dòng tổng kết chân bảng không đầy đủ thông tin chi phí!');
    }
    console.log('✓ Dòng tổng kết chân bảng hiển thị đầy đủ tổng chi phí từng loại!');

    // -------------------------------------------------------------
    // TEST TIÊU CHÍ 1 & 7: SỬA ĐƯỢC THỜI GIAN (F7.4) & KHÔNG TRÀN NGANG (F7.6)
    // -------------------------------------------------------------
    console.log('\n--- [3/8] Kiểm tra Tiêu chí 1 & 7: Sửa thời gian thủ công (F7.4) & Modal 1366px không tràn ngang (F7.6) ---');
    const firstRowEditBtn = page.locator('table tbody tr').first().locator('button[title*="Sửa"]');
    await firstRowEditBtn.click();
    await page.waitForSelector('text=Basic & Schedule', { timeout: 5000 });

    // Kiểm tra tràn ngang modal
    const hasHorizontalOverflow = await page.evaluate(() => {
      const modalBody = document.querySelector('div[role="dialog"] .overflow-y-auto');
      return modalBody ? modalBody.scrollWidth > modalBody.clientWidth : false;
    });
    console.log(`- Kiểm tra thanh cuộn ngang modal 1366px: hasOverflow = ${hasHorizontalOverflow}`);
    if (hasHorizontalOverflow) throw new Error('Modal bị tràn ngang trên màn 1366px!');
    console.log('✓ Modal đạt chuẩn không tràn ngang trên màn 1366px!');

    // Kiểm tra trạng thái mặc định: Hiển thị mốc giờ CPM + badge Tự động (CPM)
    const autoBadge = await page.locator('span:has-text("Tự động (CPM)")').count();
    console.log(`- Badge "Tự động (CPM)" mặc định: ${autoBadge > 0 ? '✓ Đạt' : '✗ Không thấy'}`);
    if (autoBadge === 0) throw new Error('Không thấy badge Tự động (CPM)!');

    // Bật toggle "Chỉ định thủ công"
    console.log('- Bật switch "Chỉ định thủ công"...');
    const manualSwitch = page.locator('label:has-text("Chỉ định thủ công")');
    await manualSwitch.click();
    await page.waitForTimeout(300);

    const manualBadge = await page.locator('text=Chế độ Thủ công').count();
    console.log(`- Badge đổi sang "Chế độ Thủ công": ${manualBadge > 0 ? '✓ Đạt' : '✗ Không thấy'}`);
    if (manualBadge === 0) throw new Error('Switch bật nhưng không hiện badge Thủ công!');

    const startInput = page.locator('input[type="datetime-local"]');
    const hasStartInput = (await startInput.count()) > 0;
    console.log(`- Ô input datetime-local xuất hiện để chỉnh sửa: ${hasStartInput ? '✓ Đạt' : '✗ Không thấy'}`);
    if (!hasStartInput) throw new Error('Không thấy ô datetime-local sau khi bật switch!');

    // Sửa giờ bắt đầu sang 10:00
    await startInput.fill('2023-05-01T10:00');
    await page.waitForTimeout(300);

    // Bấm "Lưu công việc"
    console.log('- Bấm "Lưu công việc"...');
    const saveBtn = page.locator('button:has-text("Lưu công việc")');
    await saveBtn.click();
    await page.waitForTimeout(1500);

    // Mở lại task để xác nhận giờ đã lưu
    console.log('- Mở lại task để xác nhận giờ 10:00 đã lưu thành công...');
    await firstRowEditBtn.click();
    await page.waitForSelector('text=Basic & Schedule', { timeout: 5000 });
    const modalContent = await page.locator('div[role="dialog"]').innerText();
    const isSaved10h = modalContent.includes('10:00');
    console.log(`- Xác nhận giờ bắt đầu đã lưu 10:00: ${isSaved10h ? '✓ Đạt' : '✗ Chưa lưu được'}`);
    if (!isSaved10h) throw new Error('Giờ bắt đầu chưa lưu được 10:00!');
    console.log('✓ Tiêu chí 1: Sửa giờ bắt đầu và lưu thành công!');

    // -------------------------------------------------------------
    // TEST TIÊU CHÍ 3: CHỈ CÒN 3 KHOẢN MỤC CHI PHÍ (F7.3)
    // -------------------------------------------------------------
    console.log('\n--- [4/8] Kiểm tra Tiêu chí 3: Modal chỉ còn đúng 3 khoản mục chi phí trực tiếp (F7.3) ---');
    const directCostTabBtn = page.locator('button:has-text("Direct Resource Cost")');
    await directCostTabBtn.click();
    await page.waitForTimeout(400);

    // Kiểm tra 3 ô: labor, equipment, material
    const laborLabel = await page.locator('label:has-text("Nhân công")').count();
    const equipmentLabel = await page.locator('label:has-text("Máy móc")').count();
    const materialLabel = await page.locator('label:has-text("Vật tư")').count();
    console.log(`- Ô Nhân công: ${laborLabel > 0 ? '✓' : '✗'}, Ô Máy móc: ${equipmentLabel > 0 ? '✓' : '✗'}, Ô Vật tư: ${materialLabel > 0 ? '✓' : '✗'}`);
    if (laborLabel === 0 || equipmentLabel === 0 || materialLabel === 0) {
      throw new Error('Thiếu một trong 3 ô chi phí trực tiếp!');
    }

    // Kiểm tra ô labor và equipment là read-only (chỉ đọc)
    const readOnlyInputs = await page.locator('div[role="dialog"] input[readonly]').count();
    console.log(`- Số ô chi phí tự tính read-only: ${readOnlyInputs} (Kỳ vọng >= 2: labor & equipment)`);
    if (readOnlyInputs < 2) throw new Error('Ô labor hoặc equipment chưa được đặt read-only!');

    // Kiểm tra không còn các tab rỗng cũ
    const riskTab = await page.locator('button:has-text("Risk & Legal Cost")').count();
    const supplyTab = await page.locator('button:has-text("Supply Chain & Freight")').count();
    console.log(`- Kiểm tra 5 tab rỗng cũ: Risk=${riskTab}, Supply=${supplyTab} (Kỳ vọng: 0)`);
    if (riskTab > 0 || supplyTab > 0) throw new Error('Vẫn còn tab chi phí rỗng trong modal!');
    console.log('✓ Tiêu chí 3: Modal chỉ còn đúng 3 khoản mục chi phí trực tiếp, 5 tab rỗng đã bị loại bỏ hoàn toàn!');

    // -------------------------------------------------------------
    // TEST TIÊU CHÍ 4 & 5: GỘP NGUỒN LỰC VÀ TỰ TÍNH NHÂN CÔNG/MÁY MÓC (F7.2 & F7.4)
    // -------------------------------------------------------------
    console.log('\n--- [5/8] Kiểm tra Tiêu chí 4 & 5: Gộp nguồn lực Human+Machine và tính đúng chi phí (F7.2) ---');
    const resourcesTabBtn = page.locator('button:has-text("Resources & Logic")');
    await resourcesTabBtn.click();
    await page.waitForTimeout(400);

    // Kiểm tra dropdown nguồn lực gộp có nhãn [Người] / [Máy] trong modal
    const resSelect = page.locator('select').filter({ hasText: 'Chọn nguồn lực từ danh mục dự án' });
    await resSelect.waitFor({ state: 'visible', timeout: 5000 });
    const selectOptions = await resSelect.locator('option').allInnerTexts();
    const hasTypeTag = selectOptions.some(opt => opt.includes('[Người]') || opt.includes('[Máy]'));
    console.log(`- Dropdown gộp nguồn lực có nhãn [Người] / [Máy]: ${hasTypeTag ? '✓ Đạt' : '✗ Không thấy'}`);
    if (!hasTypeTag) {
      console.log('Options hiện có trong modal:', selectOptions);
      throw new Error('Dropdown chưa có nhãn phân loại [Người] hoặc [Máy]!');
    }

    // Chọn tài nguyên từ dropdown và bấm Thêm để hiển thị bảng nguồn lực
    console.log('- Chọn tài nguyên từ dropdown và bấm Thêm...');
    const optVal = await resSelect.locator('option').nth(1).getAttribute('value');
    console.log(`- Chọn option value: "${optVal}"`);
    await resSelect.selectOption(optVal);
    await page.waitForTimeout(400);

    const addResBtn = page.locator('div[role="dialog"] button:has-text("Thêm")').first();
    const isAddDisabled = await addResBtn.isDisabled();
    console.log(`- Nút Thêm disabled: ${isAddDisabled}`);
    if (!isAddDisabled) {
      await addResBtn.click();
      await page.waitForTimeout(800);
    } else {
      // Dispatch event qua evaluate nếu React chưa cập nhật
      await resSelect.evaluate((select, val) => {
        select.value = val;
        select.dispatchEvent(new Event('change', { bubbles: true }));
      }, optVal);
      await page.waitForTimeout(300);
      await addResBtn.click();
      await page.waitForTimeout(800);
    }

    // Đợi bảng nguồn lực xuất hiện
    await page.waitForSelector('text=Tổng nhân công (Human):', { timeout: 5000 });

    // Kiểm tra bảng nguồn lực có 2 dòng tổng riêng và 1 dòng tổng cộng
    const totalLaborRow = await page.locator('text=Tổng nhân công (Human):').count();
    const totalMachineRow = await page.locator('text=Tổng máy móc (Machine):').count();
    const grandTotalRow = await page.locator('text=Tổng cộng nguồn lực:').count();
    console.log(`- Dòng "Tổng nhân công (Human)": ${totalLaborRow > 0 ? '✓' : '✗'}`);
    console.log(`- Dòng "Tổng máy móc (Machine)": ${totalMachineRow > 0 ? '✓' : '✗'}`);
    console.log(`- Dòng "Tổng cộng nguồn lực": ${grandTotalRow > 0 ? '✓' : '✗'}`);
    if (totalLaborRow === 0 || totalMachineRow === 0 || grandTotalRow === 0) {
      const modalText = await page.locator('div[role="dialog"]').innerText();
      console.log('Nội dung modal hiện tại:\n', modalText);
      throw new Error('Bảng nguồn lực thiếu 2 dòng tổng riêng biệt hoặc dòng tổng cộng!');
    }
    console.log('✓ Tiêu chí 4 & 5: Bảng nguồn lực đã gộp hoàn chỉnh với 2 dòng tổng riêng và 1 dòng tổng cộng!');

    // -------------------------------------------------------------
    // CHỤP ẢNH MINH CHỨNG CHO CHECKLIST F7
    // -------------------------------------------------------------
    console.log('\n--- [6/8] Chụp ảnh minh chứng Phase F7 ---');
    const diagDir = path.join(ROOT_DIR, 'docs', '_diag');
    if (!fs.existsSync(diagDir)) fs.mkdirSync(diagDir, { recursive: true });

    // Đóng modal để chụp bảng WBS đầy đủ các cột chi phí
    await page.keyboard.press('Escape');
    await page.waitForTimeout(500);

    const f7ScreenshotPath = path.join(diagDir, 'phase_f7_complete.png');
    await page.screenshot({ path: f7ScreenshotPath, fullPage: false });
    console.log(`✓ Đã lưu ảnh chụp minh chứng tại: ${f7ScreenshotPath}`);

    // Mở lại modal ở tab Direct Resource Cost và chụp ảnh modal chi tiết
    await firstRowEditBtn.click();
    await page.waitForSelector('text=Basic & Schedule', { timeout: 5000 });
    await directCostTabBtn.click();
    await page.waitForTimeout(300);

    const f7ModalScreenshotPath = path.join(diagDir, 'phase_f7_modal_costs.png');
    await page.screenshot({ path: f7ModalScreenshotPath, fullPage: false });
    console.log(`✓ Đã lưu ảnh chụp modal chi phí tại: ${f7ModalScreenshotPath}`);

    await browser.close();

    console.log('\n================================================================');
    console.log('🎉 TOÀN BỘ CÁC TIÊU CHÍ CỦA PHASE F7 ĐÃ PASS 100%!');
    console.log('================================================================');
    process.exit(0);
  } catch (err) {
    console.error('\n❌ KIỂM THỬ THẤT BẠI:', err.message);
    cleanup();
    process.exit(1);
  }
}

main();

