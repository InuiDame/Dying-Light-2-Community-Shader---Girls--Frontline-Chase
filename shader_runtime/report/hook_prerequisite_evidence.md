# DL2 Hook 前置证据报告

- **审计对象**：《消逝的光芒 2》（DL2）
- **证据范围**：游戏目录现有文件与 `report/render_module_diagnostic.json` 的离线只读证据
- **采集模式**：`offline_read_only`
- **游戏根目录**：`E:/SteamLibrary/steamapps/common/Dying Light 2`
- **模块目录**：`E:/SteamLibrary/steamapps/common/Dying Light 2/ph/work/bin/x64`
- **安全边界**：未启动游戏、未打开游戏进程、未注入、未写内存、未修改游戏文件；仅读取文件字节并解析 PE 头、导入、导出和 SHA-256。

## 1. 结论摘要

1. 目录中的核心模块全部为 x64 / AMD64（PE32+），主程序通过 `engine_x64_rwdi.dll` 进入引擎；引擎声明依赖 `VERSION.dll` 与 `HID.DLL`。
2. DX11 与 DX12 两套模块均存在：
   - DX11：`runtime_dx11.dll` + `rd3d11_x64_rwdi.dll`
   - DX12：`runtime_dx12.dll` + `rd3d12_x64_rwdi.dll`
3. **运行时后端未确认**。磁盘上同时存在两套后端文件，但没有进程、加载日志、命令行选择或运行时遥测证据证明当前实际使用哪一套。
4. **未发现/未确认任何 Hook 地址**：当前 `hook_signatures` 为空，没有可用 RVA、调用点、调用约定或唯一特征码。PE 入口点和导出表不能单独证明是安全 Hook 目标。
5. 目录中存在 `version.dll`、`hid.dll` 和 `GiveMeEverythingDyingLight2.asi`，因此存在代理 DLL、输入链和 ASI 多级加载风险；本报告不把它们解释为已确认的代理、已激活的 ASI 或已建立的 Hook 链。

## 2. 模块架构与职责

| 逻辑模块 | 文件 | SHA-256 | 角色/只读观察 |
|---|---|---|---|
| 主程序 | `ph/work/bin/x64/DyingLightGame_x64_rwdi.exe` | `97a0fbd16dd7c38c267032e590f3b35df81ba4badcde079643de6595eb1678f6` | x64；直接导入 `engine_x64_rwdi.dll` |
| DX11 runtime | `ph/work/bin/x64/runtime_dx11.dll` | `06374a159b2453d628bda26c1352f7ad60e4dd8347f01fd69aa3844747777ca0` | x64；导出 `MdbInit` / `MdbFrame` / `MdbVersion` |
| DX12 runtime | `ph/work/bin/x64/runtime_dx12.dll` | `48b72d0bbee2c51394f6b2c3b9dc008053e025967e65d18f230f24c84b1fc326` | x64；导出 `MdbInit` / `MdbFrame` / `MdbVersion` |
| DX11 renderer | `ph/work/bin/x64/rd3d11_x64_rwdi.dll` | `521c090f40ea0d1d01eb9334ddc2855567cfa6357d37c737b5c13ed2bef3b92f` | x64；导出 `CreateRenderer` / `DestroyRenderer` / 纹理数据函数 |
| DX12 renderer | `ph/work/bin/x64/rd3d12_x64_rwdi.dll` | `6be61f9591b8d16ab69eee8a4b9de7c1755a82bb1f6bc7441a5966b6fbcfa25b` | x64；导出 `CreateRenderer` / `DestroyRenderer` / 纹理数据函数 |
| 引擎 | `ph/work/bin/x64/engine_x64_rwdi.dll` | `a76d86c954ecd81fd6907f98f0c9448dbf35af243a62187f1f805c0e1ec4f00d` | x64；导入 `VERSION.dll`、`HID.DLL` 等基础依赖 |
| 游戏逻辑 | `ph/work/bin/x64/gamedll_ph_x64_rwdi.dll` | `28ebc63c4a1969565f5e7342647caf4d87076e3b4bf9619dff2dc67565b2d5ff` | x64；依赖引擎、资源和文件系统模块 |

**可从静态导入表确认的声明边：**

```text
DyingLightGame_x64_rwdi.exe -> engine_x64_rwdi.dll
engine_x64_rwdi.dll -> VERSION.dll
engine_x64_rwdi.dll -> HID.DLL
rd3d11_x64_rwdi.dll -> engine_x64_rwdi.dll
rd3d12_x64_rwdi.dll -> engine_x64_rwdi.dll
rd3d12_x64_rwdi.dll -> amd_fidelityfx_loader_dx12.dll
```

这些是 PE 声明依赖，不等同于运行时成功加载、实际搜索路径或初始化顺序。

## 3. 导入依赖与加载链风险

### 3.1 `version.dll`

`ph/work/bin/x64/version.dll` 存在，大小 `2,568,424`，SHA-256 为 `badc560e509eb3dc416b9c0aa9d17541ab297fb38d2fdfae52d9699d8c8aed1b`，x64，静态导入 `USER32.dll`、`KERNEL32.dll`、`GDI32.dll`、`ADVAPI32.dll`、`SHELL32.dll`、`ole32.dll`，导出数量为 861。

引擎明确导入 `VERSION.dll`，因此同目录同名 DLL 是重要的解析边界。仅凭文件名、导出数量或 PE 头，不能确认它是系统兼容实现、代理 DLL 还是其他替代品。若转发缺失、架构不匹配或初始化有副作用，故障可能表现为引擎或渲染启动失败，并被误归因于 DX11/DX12。

### 3.2 `hid.dll`

`ph/work/bin/x64/hid.dll` 存在，大小 `151,552`，SHA-256 为 `54dcaa863c0d39068be50636778228383801263dfd32e9b4403a2da38434e589`，x64，静态导入 `KERNEL32.dll`，导出数量为 49。

引擎导入 `HID.DLL`，现有 ASI 也直接导入 `HID.DLL`。该模块可能影响输入设备枚举、线程初始化和错误处理，即使目标功能是渲染，也可能改变启动时序、崩溃位置和兼容性。不能将其视为与渲染无关而直接覆盖。

### 3.3 ASI 加载链

`ph/work/bin/x64/GiveMeEverythingDyingLight2.asi` 存在，大小 `5,048,320`，SHA-256 为 `c502e4e02b63b1934874ec2973f9b1bc51344e5096f43c9765877dc86c41bcfb`，x64 PE，无导出，直接导入 `USER32.dll`、`SHELL32.dll`、`HID.DLL`、`KERNEL32.dll`、`IMM32.dll`。

ASI 文件本身不能证明 loader、激活时机或初始化顺序。可能的多级链包括 ASI loader → `.asi` → 代理 DLL → 游戏模块。多个入口叠加时，会产生搜索路径竞争、重复初始化、依赖 DLL 解析差异、架构不匹配、重复 Hook、异常卸载和难以回滚等风险。

### 3.4 组合风险判定

`version.dll` / `hid.dll` 与 ASI 同时存在时，风险不是简单相加：一条入口的初始化或导出问题可能伪装成另一条入口或 DX 后端故障。当前证据集不批准组合部署，也不批准以 ASI 绕过后端和版本确认。

## 4. 后端状态：未确认

静态证据只说明两组候选模块均在磁盘上，不能说明当前加载哪一组：

| 候选后端 | 模块对 | 关键依赖观察 |
|---|---|---|
| DX11 | `runtime_dx11.dll` + `rd3d11_x64_rwdi.dll` | renderer 依赖引擎、资源、`sl.interposer.dll`、`libxess*.dll` 等 |
| DX12 | `runtime_dx12.dll` + `rd3d12_x64_rwdi.dll` | renderer 额外声明 `amd_fidelityfx_loader_dx12.dll`，并依赖 `sl.interposer.dll`、`libxess*.dll` 等 |

需要只读加载日志、明确的启动参数/配置证据或运行时遥测，才能确认后端。不得将 DX11 的地址、偏移、调用约定或签名外推到 DX12，反之亦然。

## 5. Hook 地址结论

- `hook_signatures`: `[]`
- `hook_addresses`: `[]`
- 状态：`not_found_and_not_claimed`

当前没有登记任何唯一特征码、RVA、调用点或调用约定；不应声称已定位材质创建、绑定或绘制提交点。模块入口点、导出函数名（例如 `CreateRenderer`）和 PE 哈希都只是版本/接口证据，不是已验证的安全 Hook 地址。

**禁止的推断：**

- 不从 PE entry point 推导 Hook 点；
- 不从导出函数名推导内部调用约定或对象布局；
- 不把 DX11 偏移/签名用于 DX12；
- 不在后端未确认、签名空或多重命中时启用 runtime hook 或内存写入。

## 6. 后续前置条件

在任何运行时工作前，必须先：

1. 再次核对目标 EXE/DLL 的精确哈希与版本边界；
2. 在不修改游戏文件的前提下取得只读加载日志，确认 DX11 或 DX12；
3. 仅针对已确认后端验证版本化、唯一命中的特征码，并记录预期命中数；
4. 证明调用约定、线程上下文、失败回退与卸载路径；
5. 在完成以上证据前保持 `runtime_hook.enabled=false`、`allow_memory_write=false` 和日志模式。

## 7. 证据来源与限制

本报告以 `report/render_module_diagnostic.json` 为主，并对游戏目录中列出的代理 DLL、ASI 和 DX12 FidelityFX loader 做了只读 PE 检查。静态文件证据不能替代运行时加载日志，不能证明当前后端、ASI 激活状态、代理转发正确性或 Hook 可行性。报告明确不包含游戏启动、注入、内存写入或游戏文件修改。
