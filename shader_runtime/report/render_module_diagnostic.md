# DL2 渲染模块只读诊断

- 游戏根目录：`E:/SteamLibrary/steamapps/common/Dying Light 2`
- 采集模式：离线、只读（未启动游戏、未注入、未写内存、未修改游戏文件）
- 运行时后端：`DX11`（已有日志明确证据）
- 证据：`ph/work/bin/x64/GiveMeEverything/GiveMeEverything.log` 中的 `first present drawn with DirectX 11`
- Hook 特征码：空

## 关键模块

| 逻辑模块 | 文件 | 大小 | SHA-256 | PE/架构 | Entry RVA | ImageBase | SizeOfImage |
|---|---|---:|---|---|---|---|---:|
| DyingLightGame | `ph/work/bin/x64/DyingLightGame_x64_rwdi.exe` | 1,953,344 | `97a0fbd16dd7c38c267032e590f3b35df81ba4badcde079643de6595eb1678f6` | x64 / `0x8664` | `0x83258` | `0x140000000` | 1,970,176 |
| runtime_dx11 | `ph/work/bin/x64/runtime_dx11.dll` | 5,057,536 | `06374a159b2453d628bda26c1352f7ad60e4dd8347f01fd69aa3844747777ca0` | x64 / `0x8664` | `0x4748cc` | `0x180000000` | 5,087,232 |
| runtime_dx12 | `ph/work/bin/x64/runtime_dx12.dll` | 5,057,024 | `48b72d0bbee2c51394f6b2c3b9dc008053e025967e65d18f230f24c84b1fc326` | x64 / `0x8664` | `0x4745c8` | `0x180000000` | 5,087,232 |
| rd3d11 | `ph/work/bin/x64/rd3d11_x64_rwdi.dll` | 2,862,656 | `521c090f40ea0d1d01eb9334ddc2855567cfa6357d37c737b5c13ed2bef3b92f` | x64 / `0x8664` | `0x85a2c` | `0x180000000` | 15,507,456 |
| rd3d12 | `ph/work/bin/x64/rd3d12_x64_rwdi.dll` | 1,631,296 | `6be61f9591b8d16ab69eee8a4b9de7c1755a82bb1f6bc7441a5966b6fbcfa25b` | x64 / `0x8664` | `0x11807c` | `0x180000000` | 1,646,592 |
| engine_x64 | `ph/work/bin/x64/engine_x64_rwdi.dll` | 42,361,920 | `a76d86c954ecd81fd6907f98f0c9448dbf35af243a62187f1f805c0e1ec4f00d` | x64 / `0x8664` | `0x19d7c34` | `0x180000000` | 48,062,464 |
| gamedll_ph | `ph/work/bin/x64/gamedll_ph_x64_rwdi.dll` | 59,536,448 | `28ebc63c4a1969565f5e7342647caf4d87076e3b4bf9619dff2dc67565b2d5ff` | x64 / `0x8664` | `0x241eb3c` | `0x180000000` | 62,713,856 |

## 结论

PE 头与哈希已登记，可作为离线版本边界。现有日志已经明确记录本次运行首次 Present 使用 DirectX 11，因此本次运行的后端证据为 DX11。该证据仍不提供材质绑定位置、Hook 地址或调用约定；后续仍需在不修改文件的前提下进行材质/绘制路径的只读分析。
