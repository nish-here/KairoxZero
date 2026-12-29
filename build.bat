1@echo off
pushd "%~dp0engine"
where g++ >nul 2>nul
if %errorlevel%==0 (
    g++ -O3 -std=c++17 -static engine.cpp -o engine.exe
) else (
    cl /O2 /EHsc /std:c++17 engine.cpp /Fe:engine.exe
)
if %errorlevel%==0 (echo Built engine.exe) else (echo Build failed)
popd