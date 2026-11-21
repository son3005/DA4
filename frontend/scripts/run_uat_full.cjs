const { spawn } = require('child_process');
const path = require('path');
const http = require('http');

const PYTHON_PATH = 'D:\\Develop\\Anaconda\\envs\\cho_vui\\python.exe';
const ROOT_DIR = path.resolve(__dirname, '../..');
const BACKEND_DIR = path.join(ROOT_DIR, 'backend');
const FRONTEND_DIR = path.join(ROOT_DIR, 'frontend');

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
    if (ok) {
      console.log(`✓ ${name} đã sẵn sàng tại ${url}`);
      return true;
    }
    process.stdout.write(`Đang đợi ${name}... (${i + 1}/${maxRetries})\r`);
    await new Promise((r) => setTimeout(r, 800));
  }
  throw new Error(`Timeout chờ ${name} khởi động tại ${url}`);
}

async function main() {
  console.log('🚀 Đang khởi động Backend FastAPI & Frontend Vite...');

  // 1. Start Backend
  const backend = spawn(PYTHON_PATH, ['-m', 'uvicorn', 'main:app', '--host', '127.0.0.1', '--port', '8000'], {
    cwd: BACKEND_DIR,
    stdio: 'inherit',
  });

  // 2. Start Frontend
  const frontend = spawn('cmd.exe', ['/c', 'npx', 'vite', '--host', '127.0.0.1', '--port', '5173'], {
    cwd: FRONTEND_DIR,
    stdio: 'inherit',
  });

  const cleanup = () => {
    console.log('🧹 Đang dọn dẹp tiến trình...');
    try { backend.kill(); } catch {}
    try { frontend.kill(); } catch {}
    try { spawn('taskkill', ['/F', '/IM', 'python.exe', '/T']); } catch {}
  };

  process.on('exit', cleanup);
  process.on('SIGINT', cleanup);
  process.on('SIGTERM', cleanup);

  try {
    await waitForServer('http://127.0.0.1:8000/health', 'Backend FastAPI');
    await waitForServer('http://127.0.0.1:5173/', 'Frontend Vite');

    console.log('📸 Bắt đầu chụp 9 ảnh UAT qua Playwright...');
    const captureScript = path.join(__dirname, 'capture_uat_screenshots.cjs');
    
    await new Promise((resolve, reject) => {
      const p = spawn('node', [captureScript], {
        cwd: FRONTEND_DIR,
        stdio: 'inherit',
      });
      p.on('close', (code) => {
        if (code === 0) resolve();
        else reject(new Error(`capture_uat_screenshots.cjs thoát với mã ${code}`));
      });
    });

    console.log('🎉 Toàn bộ 9 ảnh UAT đã được chụp thành công!');
  } finally {
    cleanup();
  }
}

main().catch((err) => {
  console.error('❌ Lỗi:', err);
  process.exit(1);
});
