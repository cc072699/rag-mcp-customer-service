# ShopPulse AI — Windows 一键启动脚本
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "正在创建 Python 3.11 虚拟环境并安装依赖..." -ForegroundColor Cyan
    py -3.11 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt -i http://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com
}

if (-not (Test-Path "frontend\dist\index.html")) {
    Write-Host "正在构建前端静态产物..." -ForegroundColor Cyan
    Push-Location frontend
    npm install --registry=https://registry.npmmirror.com --no-audit --no-fund
    npm run build
    Pop-Location
}

Write-Host "启动 ShopPulse AI 单进程全栈工作台: http://localhost:8000" -ForegroundColor Green
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
