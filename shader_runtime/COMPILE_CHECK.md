# Native compile check

本工程当前只允许离线配置检查；默认不会构建 DLL，也不会启动游戏、打开游戏进程或注入模块。

## 已验证环境

- CMake `4.5.0-rc3`
- Visual Studio 18 2026 / MSVC `19.51.36260.0`
- Windows SDK `10.0.26100.0`
- Python `3.13.14`；离线单元测试：7 项通过

## 安全的默认配置检查

```text
cmake -S D:/workplace2/DL2/shader_runtime -B <build-dir>
```

该命令仅生成构建文件。`DL2_BUILD_RUNTIME_STUB` 默认是 `OFF`，因此不会生成 native target 或 DLL。

## 诊断 stub 的当前状态

可显式启用并编译安全的离线 DLL stub：

```text
cmake -S D:/workplace2/DL2/shader_runtime -B <build-dir> -DDL2_BUILD_RUNTIME_STUB=ON
cmake --build <build-dir> --config Debug --target dl2_player_shader_runtime
```

`src/runtime_stub.cpp` 只导出静态版本字符串 `dl2_runtime_stub_version`，`DllMain` 仅返回 `TRUE`。它不会打开游戏进程、扫描或写入内存、注入模块，也不会自动部署；开关仍默认是 `OFF`。

## 本地 Stub 加载自检

编译完成后，仅从独立的 `build_stub/Debug` 目录加载 DLL，并调用版本导出验证产物；以下命令不会启动游戏或附加到任何进程：

```text
python -c "import ctypes,pathlib; p=pathlib.Path(r'D:/workplace2/DL2/shader_runtime/build_stub/Debug/dl2_player_shader_runtime_stub.dll'); d=ctypes.WinDLL(str(p)); d.dl2_runtime_stub_version.restype=ctypes.c_char_p; v=d.dl2_runtime_stub_version(); assert v == b'dl2-player-shader-runtime-stub/0.1 offline-safe', v; print(v.decode('ascii'))"
```

预期输出：`dl2-player-shader-runtime-stub/0.1 offline-safe`。如果 DLL 不存在、无法加载、导出缺失或版本字符串不匹配，均视为自检失败：记录错误并回退到离线扫描/报告模式，保持原版材质，不启动游戏，不注入，不读写游戏进程内存，不修改或部署任何游戏文件。不要通过重试加载游戏目录中的 DLL 来绕过失败；修复后重新构建独立 stub，再执行自检。

## 本地 Stub 宿主测试

宿主只加载用户指定的本地测试 DLL，并调用 `dl2_runtime_stub_version`；默认路径为
`build_stub/Debug/dl2_player_shader_runtime_stub.dll`。它不会打开游戏进程、注入、复制或部署文件。

```text
cd D:/workplace2/DL2/shader_runtime
python src/runtime_stub_host.py
python src/runtime_stub_host.py D:/path/to/your/test_stub.dll
```

## 离线测试

```text
cd D:/workplace2/DL2/shader_runtime
python -m unittest discover -s tests
```
