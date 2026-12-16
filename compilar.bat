@echo off
REM Compila CompresorImagenes.exe (queda en la carpeta dist\)
cd /d "%~dp0"
python -m pip install --upgrade -r requirements-build.txt || goto :error
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name CompresorImagenes ^
  --collect-binaries imageio_ffmpeg --collect-data imageio_ffmpeg ^
  compresor_imagenes.py || goto :error
echo.
echo Listo: dist\CompresorImagenes.exe
pause
exit /b 0
:error
echo.
echo Hubo un error durante la compilacion.
pause
exit /b 1
