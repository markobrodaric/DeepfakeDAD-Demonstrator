@echo off
setlocal
cd /d "%~dp0"
title DeepfakeDAD - Setup
 echo.
 echo DeepfakeDAD Demonstrator - developer setup
 echo Python 3.10 or 3.11 x64 required: https://www.python.org/downloads/
 echo.
if exist ".venv\Scripts\python.exe" goto venv_ready
py -3.11 -c "import struct; assert struct.calcsize('P') == 8" >nul 2>&1
if not errorlevel 1 (
  py -3.11 -m venv .venv
  if errorlevel 1 goto failed
  goto venv_ready
)
py -3.10 -c "import struct; assert struct.calcsize('P') == 8" >nul 2>&1
if not errorlevel 1 (
  py -3.10 -m venv .venv
  if errorlevel 1 goto failed
  goto venv_ready
)
python -c "import sys,struct; assert sys.version_info[:2] in [(3,10),(3,11)] and struct.calcsize('P') == 8" >nul 2>&1
if errorlevel 1 goto failed
python -m venv .venv
if errorlevel 1 goto failed
:venv_ready
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install --upgrade pip
if errorlevel 1 goto failed
"%PY%" -m pip install -r requirements-base.txt
if errorlevel 1 goto failed
 echo.
 echo 1 - NVIDIA CUDA ^(PyTorch cu128, recommended for RTX 30/40/50 series^)
 echo 2 - CPU only ^(no NVIDIA GPU required^)
 echo 3 - Developer tests only ^(no AI dependencies; not for detection^)
choice /c 123 /n /m "Select 1, 2 or 3: "
if errorlevel 3 goto done
if errorlevel 2 goto cpu
if errorlevel 1 goto cuda
goto failed
:cuda
"%PY%" -m pip install --upgrade --force-reinstall --no-deps torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu128
if errorlevel 1 goto failed
goto hcsi
:cpu
"%PY%" -m pip install --upgrade --force-reinstall --no-deps torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cpu
if errorlevel 1 goto failed
:hcsi
"%PY%" -m pip install -r requirements-hcsi.txt filelock typing-extensions sympy networkx jinja2 fsspec setuptools
if errorlevel 1 goto failed
"%PY%" -m pip install --no-deps retinaface-pytorch==0.0.8
if errorlevel 1 goto failed
"%PY%" -c "import torch, torchvision, timm; from retinaface.pre_trained_models import get_model; print('Torch:',torch.__version__,'CUDA available:',torch.cuda.is_available())"
if errorlevel 1 goto failed
:done
 echo.
 echo Setup complete. Double-click run_windows.bat to start.
pause
exit /b 0
:failed
 echo.
 echo Setup failed. Check the error above. Python 3.10 or 3.11 64-bit and internet access are required.
pause
exit /b 1
