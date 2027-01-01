# DL2 导出符号候选（只读分析）

- 游戏根目录：`E:/SteamLibrary/steamapps/common/Dying Light 2`
- 模块目录：`E:/SteamLibrary/steamapps/common/Dying Light 2/ph/work/bin/x64`
- 范围：`offline_read_only`（仅读取文件字节和 PE 导出名）
- 运行时后端：**未确认**（DX11/DX12 两套文件均存在）
- 安全边界：未启动游戏、未打开进程、未注入、未写内存、未修改游戏文件。

## 结论

**本报告只生成后续核验用的导出符号候选，不确认任何 Hook 地址、调用约定或运行时后端。** PE 导出名是接口线索；没有 RVA、调用点、对象布局、唯一特征码和运行时加载证据，不能把这些导出当作安全 Hook 目标。

## 导出清单与候选

| 模块 | 导出总数 | 候选导出（静态名称） | 解释 |
|---|---:|---|---|
| `DyingLightGame` | 4 | `D3D12SDKPath`；`D3D12SDKVersion`；`AmdPowerXpressRequestHighPerformance`；`NvOptimusEnablement` | loader/SDK metadata exports; not a render hook target |
| `runtime_dx11` | 3 | `MdbInit`；`MdbFrame`；`MdbVersion` | runtime lifecycle exports; backend-specific pair candidate only |
| `runtime_dx12` | 3 | `MdbInit`；`MdbFrame`；`MdbVersion` | runtime lifecycle exports; backend-specific pair candidate only |
| `rd3d11` | 26 | `CreateRenderer`；`DestroyRenderer`；`GetTextureDataFuncs`；`SetTextureDataFuncs`；`IsTexStreamedIn` | renderer lifecycle/texture callback exports; static interface candidates only |
| `rd3d12` | 12 | `CreateRenderer`；`DestroyRenderer`；`GetTextureDataFuncs`；`SetTextureDataFuncs`；`IsTexStreamedIn` | renderer lifecycle/texture callback exports; static interface candidates only |
| `engine_x64` | 39329 | `??0CMaterialData@MED@@QEAA@IV?$string_const@D@ttl@@EW4TYPE@EMaterialLoadFlags@@@Z`；`??0CMaterialData@MED@@QEAA@XZ`；`??4CMaterialData@MED@@QEAAAEAV01@$$QEAV01@@Z`；`??0CMaterialResource@MED@@QEAA@$$QEAV01@@Z`；`??0CMaterialResource@MED@@QEAA@AEBV01@@Z`；`??0CMaterialResource@MED@@QEAA@PEAVCMaterialSlot@1@AEBV01@@Z`；`??0CMeshResource@MED@@QEAA@PEAVCModelSlot@1@AEBV01@@Z`；`??0CMeshResource@MED@@QEAA@PEAVCModelSlot@1@AEBV?$string_base@D@ttl@@@Z`；`?SetMaterialsListNeedsInitialization@CMeshResource@MED@@QEAAX_N@Z`；`??0CMaterialsList@MED@@QEAA@PEAVCMeshResource@1@@Z`；`??0CMaterialsList@MED@@QEAA@PEAVCMeshResource@1@AEBV01@@Z`；`?LoadObjectProperties@CMaterialsList@MED@@QEAAXAEBVMember@IReader@dom@@@Z`；`?set_graphics_shader_level@gpu_context@sentry@engine@@QEAAXH@Z`；`?set_supports_compute_shaders@gpu_context@sentry@engine@@QEAAX_N@Z`；`?set_supports_geometry_shaders@gpu_context@sentry@engine@@QEAAX_N@Z` | readable exported C++ material/mesh/GPU-state names; representative inventory only |
| `gamedll_ph` | 10 | `InitializeGameScriptDLL`；`ShutdownGameScriptDLL`；`GuiGatherResources`；`GetGameDirectoryNameOnConsoles`；`sdgiCreate` | game/module bootstrap exports; not a render hook target by themselves |

## 候选状态

- 所有候选的 `rva`、`va`、`ordinal`、`calling_convention` 均为空/未确认。
- `runtime_dx11` 与 `runtime_dx12` 的 `MdbInit/MdbFrame/MdbVersion` 仅表示运行时接口名；不能证明当前后端或内部调用点。
- `rd3d11` 与 `rd3d12` 的 `CreateRenderer`、`DestroyRenderer`、纹理数据函数仅表示渲染器接口名；不能证明 Hook 安全性。
- `engine_x64` 的 C++ 导出代表可见的材质/网格/GPU 状态命名；导出名不等于已确认的材质绑定或绘制提交点。
- `gamedll_ph` 和主程序导出属于模块/启动接口线索，不应直接作为渲染 Hook 目标。

## 当前明确不能确认的事项

1. 当前实际使用 DX11 还是 DX12；磁盘同时存在两套模块，缺少进程/加载日志/命令行/遥测证据。
2. 任一 Hook 地址、RVA、调用点、对象布局或调用约定；当前 `hook_addresses` 与 `hook_signatures` 均为空。
3. 任何导出是否可安全拦截、是否有唯一命中、线程上下文、失败回退和卸载路径。

## 后续证据要求

1. 先用只读加载日志确认后端并核对精确哈希。
2. 再对已确认后端做版本化唯一特征码扫描并记录命中数。
3. 证明调用约定、对象布局、线程上下文和回滚路径后，才可评估运行时 Hook。
4. 在证据完成前保持 `runtime_hook.enabled=false`、`allow_memory_write=false` 和日志模式。

来源：`report/render_module_diagnostic.json`、`report/hook_prerequisite_evidence.json`。
