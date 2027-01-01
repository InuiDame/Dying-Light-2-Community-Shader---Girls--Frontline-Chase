@echo off
setlocal
set ROOT=D:\workplace2\DL2\shader_runtime
set PYTHONPATH=%ROOT%
python "%ROOT%\src\player_material_scan.py" --pak "E:\SteamLibrary\steamapps\common\Dying Light 2\ph\source\data2.pak" --out "%ROOT%\report\player_census.json"
endlocal
