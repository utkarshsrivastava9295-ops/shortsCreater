const path = require('path');
const { spawn } = require('child_process');

const backendDir = path.join(__dirname, 'backend');
const isWin = process.platform === 'win32';
const py = isWin
  ? path.join(backendDir, '.venv', 'Scripts', 'python.exe')
  : path.join(backendDir, '.venv', 'bin', 'python');

const proc = spawn(py, ['-m', 'uvicorn', 'app.main:app', '--reload', '--host', '127.0.0.1', '--port', '8000'], {
  cwd: backendDir,
  stdio: 'inherit',
  shell: isWin,
});

proc.on('error', (err) => {
  console.error('Failed to start backend. Ensure you have run: cd backend && python -m venv .venv && pip install -r requirements.txt');
  process.exit(1);
});
proc.on('exit', (code) => process.exit(code || 0));
