# DL2 玩家专用材质 / Shader 原型

## 当前阶段：独立社区着色器配置与模型选择层

本阶段新增了模型无关的社区着色器配置层，以及供 DL2 Mods Menu 后续接入的模型选择配置桥接。它们与具体米什缇网格和游戏内 Hook 分离，便于后续添加其它模型。

新增文件：

- `config/community_profiles.json`：独立的社区 PBR 配置、模型注册表和菜单字段定义；
- `config/DL2CommunityModels.ini`：菜单桥接配置，当前默认 `mishty_01`，切换策略为重启生效；
- `src/profile_registry.py`：注册表加载、校验和模型回退解析；
- `tests/test_profile_registry.py`：注册表单元测试；
- `report/community_shader_model_menu_design.json`：当前接口与边界报告。

当前已经实现的是可复用的配置/识别契约，不是已经完成的运行时 GPU Shader Hook。现有 `DL2ModsMenu.dll` 只确认有 `dl2mm_create_game` 导出，没有确认允许第三方 DLL 注入自定义菜单项的公开 ABI，因此不会伪造“菜单已经可以切换模型”的结论。


本目录是《消逝的光芒 2》玩家专用材质方案的第一阶段原型。它只扫描 `.pak` 中的玩家装配与材质线索，生成证据报告；**不会启动游戏、不会打开游戏进程、不会注入 DLL、不会修改内存，也不会改写游戏文件**。

目标是先把“哪些资源明确属于玩家”固定下来，再为后续原生渲染 Hook 建立可回退的边界。只有在特征码唯一命中、版本确认、并通过实机日志验证后，才考虑启用运行时覆盖。

## 已实现

- `src/player_material_scan.py`
  - 扫描 ZIP 兼容的 `data#.pak`；
  - 识别 `player_tpp_skeleton.model` / `player_fpp_skeleton.model` 及朝圣者装配；
  - 识别玩家躯干、手部、前臂材质名称；
  - 明确排除 `sh_npc_aiden`、`npc_aiden_hair`、`man_tpp_biomarker_b` 等共享/NPC 资源；
  - 读取装配 `.model` JSON 的 `slots` / `meshResources`，对槽 UID、字段类型、资源和材质编号做安全校验；
  - 输出 `player_assembly_slot_census`（模型/槽/非空槽/资源计数及逐模型槽明细），损坏 JSON 只记录错误、不阻断整体扫描。
- `config/player_shader.json`
  - 默认关闭 runtime hook；
  - 默认禁止内存写入；
  - 特征码非唯一时禁用；
  - 默认保留原版材质并仅日志模式。
- `config/mishty_pbr.json`
  - 固化 R14 审计后的米什缇 PBR 通道语义：`_d`/`_n`/`_rmo`、法线 G 翻转、RMO 的 roughness/AO 通道与 AO 底线；
  - 保留 DL2 stock `grf` Fresnel 和共享 detail，禁止把 Blender 预览当作 PBR 真值；
  - 明确四个固定 SDB 槽的已知语义错槽风险；
  - 仅作离线配置，runtime hook、内存写入和游戏文件修改均关闭。
- `tests/test_player_material_scan.py`
  - 对资源分类、PAK 扫描和安全默认值做单元测试。
- `CMakeLists.txt`
  - 预留未来原生 C++ 工程入口，但默认不构建 DLL。
- `src/runtime_stub_host.py`
  - 离线本地测试宿主，只允许加载 `build_stub/Debug/` 白名单内的 DLL；
  - 加载前只读校验 PE 格式、x64 架构，并支持 SHA-256 固定值校验；
  - 只调用 `dl2_runtime_stub_version` 导出，不启动或打开游戏进程、不注入、不复制文件、不部署文件。
- `src/pe_diagnostic.py`
  - 只读解析指定 EXE/DLL 的 DOS/PE 头、架构、文件版本资源（如存在）、导入 DLL、导出符号、文件大小和 SHA-256；
  - 仅以 Python 标准库读取字节，不打开进程、不加载模块、不注入、不写回或自动部署。
- `tests/test_pe_diagnostic.py`
  - 使用本地 Stub DLL（若已构建）和临时非 PE 文件验证诊断结果与只读边界。
- `src/pe_dependency_analyzer.py`
  - 接收一组 EXE/DLL，以 `pe_diagnostic` 的字节解析结果为输入；
  - 输出每个模块的 imports、按本地模块名（大小写不敏感）匹配的依赖边、未在输入集合中出现的缺失依赖候选；
  - 输出输入集合及依赖边的架构一致性，重复本地模块名标记为歧义；
  - 全程只读文件字节，不打开进程、不加载 DLL、不搜索或修改模块。
- `tests/test_pe_dependency_analyzer.py`
  - 覆盖本地边、缺失候选、大小写不敏感匹配、重复名歧义和 x86/x64 架构失配。

## 运行离线扫描

在项目根目录执行：

```text
set PYTHONPATH=D:/workplace2/DL2/shader_runtime
python -m unittest discover -s D:/workplace2/DL2/shader_runtime/tests
python D:/workplace2/DL2/shader_runtime/src/player_material_scan.py \
  --pak E:/SteamLibrary/steamapps/common/Dying Light 2/ph/source/data2.pak \
  --out D:/workplace2/DL2/shader_runtime/report/player_census.json
```

扫描器会拒绝把报告写入已知游戏目录；默认输出为工程内 `report/player_census.json`。

Windows shell 也可以把参数写成一行。报告仅用于分析，不会自动部署。

## 本地 Stub 加载自检（离线）

需要确认 native stub 能在**本地自检进程**中加载时，先显式构建到独立目录，再用 Python `ctypes` 调用唯一的版本导出；该过程不是游戏启动、不是 DLL 注入，也不会把文件复制到游戏目录：

```text
cmake -S D:/workplace2/DL2/shader_runtime -B D:/workplace2/DL2/shader_runtime/build_stub -DDL2_BUILD_RUNTIME_STUB=ON
cmake --build D:/workplace2/DL2/shader_runtime/build_stub --config Debug --target dl2_player_shader_runtime
python -c "import ctypes,pathlib; p=pathlib.Path(r'D:/workplace2/DL2/shader_runtime/build_stub/Debug/dl2_player_shader_runtime_stub.dll'); d=ctypes.WinDLL(str(p)); d.dl2_runtime_stub_version.restype=ctypes.c_char_p; v=d.dl2_runtime_stub_version(); assert v == b'dl2-player-shader-runtime-stub/0.1 offline-safe', v; print(v.decode('ascii'))"
```

预期输出为 `dl2-player-shader-runtime-stub/0.1 offline-safe`。只允许加载上述构建目录中的 DLL；不要从游戏目录加载、不要让游戏进程加载，也不要将 DLL 部署或重命名为游戏模块。

如果配置、编译、DLL 加载、导出符号或版本字符串任一步失败，立即停止自检并回退到离线扫描/报告模式（保留原版材质、`runtime_hook.enabled=false`、`allow_memory_write=false`）；不要尝试启动游戏、注入、写内存或修改游戏文件。失败日志应保留用于诊断，修复并重新构建后再重复自检。

## 当前已记录的版本指纹

已对本机 DL2 1.31 安装中的关键模块做只读 SHA-256 指纹记录，文件为 `signatures/module_fingerprint.json`。记录对象包括游戏 EXE、`runtime_dx11.dll`、`runtime_dx12.dll`、`rd3d11_x64_rwdi.dll` 和 `rd3d12_x64_rwdi.dll`。

这只是版本证据，不代表已经确认运行后端，也不代表已经找到可用 Hook。当前 `runtime_backend` 仍为 `not_confirmed`，特征码列表为空。

## 只读渲染后端证据扫描

新增 `src/runtime_backend_evidence.py`，只读取指定的日志、INI、配置或文本证据：

- 仅把 `runtime_dx11` / `rd3d11` / `DX11` 等文本识别为 DX11 候选线索；
- 仅把包含明确“renderer/backend selected/active/using/initialized”语义的单一后端日志行标记为显式证据；
- 模块文件名、配置提及和单独的 DLL 存在都不会被当作运行时确认；
- 不启动游戏、不查询进程、不读取内存、不加载 DLL、不生成 Hook 地址。

本机当前离线报告 `report/runtime_backend_evidence.json` 的结果为：

```text
status = explicit_log_evidence
candidate_backends = [DX11]
confirmed_backends = [DX11]
runtime_confirmed = true
```

证据来自现有 `GiveMeEverything.log` 中的明确记录：`first present drawn with DirectX 11`。这确认了该日志对应的那次运行使用 DX11；它不等于已找到材质 Hook，也不等于可以直接修改游戏运行时。

## 已确认 DX11 后端后的离线候选扫描

新增 `src/string_candidates.py`，对已确认的 DX11 模块做只读 ASCII/UTF-16LE 字符串候选扫描：

```text
runtime_dx11.dll       79 个候选
rd3d11_x64_rwdi.dll  1008 个候选
```

报告：`report/dx11_string_candidates.json`

候选只按文本关键词分为 renderer/resource/material/shader 四类，并保留偏移、编码和 SHA-256。它们是后续人工核验的索引，不是函数地址、不是特征码，也不代表可以安全 Hook。扫描器不加载 DLL、不启动游戏、不访问进程、不修改内存。

## DX11 字符串上下文索引

新增 `src/string_context.py`，为候选字符串补充：

- 所在 PE 原始节区（如 `.rdata`、`.data`）；
- 候选字符串前后窗口；
- 邻近可打印 ASCII 文本；
- 原始偏移、编码、SHA-256；
- 明确的 `no_hook_claim` 和空 `hook_signatures`。

报告：`report/dx11_string_context.json`

当前统计：

```text
runtime_dx11.dll       79 个上下文
rd3d11_x64_rwdi.dll  1008 个上下文
```

上下文索引仍然只是离线证据整理，不表示字符串被代码引用，也不表示已经找到材质绑定或绘制提交点。

## DX11 字符串静态引用索引

新增 `src/string_references.py`，对候选字符串执行保守的 x64 RIP-relative 静态扫描：

- 仅检查 `LEA [RIP+disp32]` 和 `MOV [RIP+disp32]` 两类字节模式；
- 只在 PE `.text` / `CODE` 原始节区中寻找引用；
- 输出指令原始文件偏移、目标字符串偏移、字节序列和候选文本；
- 不做完整反汇编、不解析调用约定、不推导运行时地址、不生成 Hook 特征码。

报告：`report/dx11_string_references.json`

当前结果：

```text
runtime_dx11.dll       79 个字符串候选，0 个静态引用命中
rd3d11_x64_rwdi.dll  1008 个字符串候选，2 个静态引用命中
```

其中两个 `rd3d11` 命中分别包含 `Map` / `CreateShaderResourceView` 文本附近的 RIP-relative 引用。它们是静态线索，不能直接当作材质绑定点或 Hook 目标。

## DX11 静态引用聚类

新增 `src/reference_clusters.py`，按 `.text` 中引用指令的文件偏移距离聚类，并统计每个聚类的字符串类别：

```text
runtime_dx11.dll       0 个引用，0 个聚类
rd3d11_x64_rwdi.dll    2 个引用，2 个聚类
```

当前两个 `rd3d11` 聚类分别对应：

- `g_ImmediateDeviceContext->Map(... D3D11_MAP_READ ...)`：renderer 类静态文本；
- `g_D3DDev->CreateShaderResourceView(...)`：resource 类静态文本。

由于两处指令距离超过当前聚类窗口，它们保持为两个独立的 `single_static_text` 证据。该结果不表示已找到材质绑定路径或 Hook 位置。

## DX11 静态引用字节窗口

新增 `src/reference_windows.py`，对静态引用点提取前后字节窗口并做非常保守的控制流字节提示：

- `call_rel32`；
- `jmp_rel32` / `jmp_rel8`；
- 常见短条件分支字节。

报告：`report/dx11_reference_windows.json`

当前结果：

```text
runtime_dx11.dll       0 个窗口
rd3d11_x64_rwdi.dll    2 个窗口
```

两个 `rd3d11` 窗口分别出现：

```text
引用 306879：call_rel32、conditional_branch_rel8
引用 348526：jmp_rel8、conditional_branch_rel8
```

这些只是字节级控制流提示，不是完整反汇编，不代表函数边界、调用目标或 Hook 可行性。

## DX11 PE 函数边界辅助分析

新增 `src/pe_function_table.py`，读取 PE 异常目录中的 x64 `RUNTIME_FUNCTION` 条目，并把静态字符串引用映射到可能的函数范围：

```text
runtime_dx11.dll       5928 个 RUNTIME_FUNCTION，0 个字符串引用映射
rd3d11_x64_rwdi.dll    1739 个 RUNTIME_FUNCTION，2 个字符串引用，2 个落入函数范围
```

`rd3d11` 两个映射结果：

```text
引用 306879 -> begin_rva 0x4B59E，end_rva 0x4BD00（十进制报告为 308638-310528）
引用 348526 -> begin_rva 0x55CC0，end_rva 0x55E3C（十进制报告为 351424-351804）
```

函数表只证明引用落在某个静态函数范围内，不提供反汇编语义、调用约定、唯一材质路径或 Hook 可行性。

## DX11 静态 CALL/JMP 目标索引

新增 `src/call_targets.py`，对 `.text` 节区中的相对 `CALL/JMP` 做只读目标计算，并检查目标是否落入代码范围和 `RUNTIME_FUNCTION`：

```text
runtime_dx11.dll       23,582 个相对目标，0 个靠近字符串引用
rd3d11_x64_rwdi.dll     7,127 个相对目标，5 个靠近字符串引用
```

`rd3d11` 的 5 个邻近目标中：

- 4 个出现在 `Map` 相关引用窗口附近，其中 3 个目标不落入已登记函数，1 个目标落入函数表；
- 1 个 `jmp_rel8` 出现在 `CreateShaderResourceView` 相关窗口附近，并落入函数范围。

报告：`report/dx11_call_targets.json`

这里的“靠近”只表示文件偏移窗口距离，不表示真实调用链；相对目标解析也不等价于完整反汇编或 Hook 目标确认。

## DX11 静态调用目标函数聚类

新增 `src/call_target_clusters.py`，将邻近字符串引用窗口中的 CALL/JMP 目标按目标 `RUNTIME_FUNCTION` 聚类，并保留调用方向：

```text
runtime_dx11.dll       23,582 个目标，0 个相关聚类
rd3d11_x64_rwdi.dll     7,127 个目标，3 个相关聚类
```

`rd3d11` 的 3 个聚类：

- `RVA 351424-351804`：1 个 `jmp_rel8`，同一静态目标函数；
- `RVA 441968-442015`：1 个 `call_rel32`，同一静态目标函数；
- 3 个 `call_rel32`：目标落在代码节，但未匹配到 `RUNTIME_FUNCTION`，保持 `unmapped_static_target`。

报告：`report/dx11_call_target_clusters.json`

这些聚类仅描述静态字节关系，不表示真实运行时调用链、材质路径或 Hook 可行性。

## DX11 静态资源路径证据图

新增 `src/resource_evidence_graph.py`，把调用目标函数聚类与引用窗口的 renderer/resource/material 关键词关联成静态证据节点：

```text
runtime_dx11.dll       0 个证据节点
rd3d11_x64_rwdi.dll    3 个证据节点
```

`rd3d11` 的 3 个节点均保留 renderer/resource 类关键词：

- 2 个属于已映射 `RUNTIME_FUNCTION` 的静态函数节点；
- 1 个属于未映射的静态目标节点，标签保持 `unmapped_static_target`。

报告：`report/dx11_resource_evidence_graph.json`

该图只表示离线文本和字节证据之间的关联，不表示真实运行时调用链、材质绑定路径或玩家专用渲染路径。

## DX11 资源证据优先级评分

新增 `src/evidence_scoring.py`，对静态证据节点做可解释的优先级评分：

- resource 关键词：+15；
- material 关键词：+10；
- renderer 关键词：+5；
- 已映射静态函数：+15；
- `CreateShaderResourceView` 资源创建候选：+35；
- 未映射目标强制封顶并标记低置信度。

报告：`report/dx11_evidence_priority.json`

当前结果：

```text
runtime_dx11.dll       无证据节点
rd3d11_x64_rwdi.dll    2 个 medium_static_candidate（35 分）
                        1 个 unmapped_low_confidence（20 分）
```

评分只用于安排人工核验顺序，不代表函数语义、运行时材质路径或 Hook 可行性。

## 首个可运行离线版本

当前已经形成第一个可运行版本，但它是**离线安全版本**，不是游戏内运行时插件：

```text
build_stub/Debug/dl2_player_shader_runtime_stub.dll
```

构建和自检结果：

```text
cmake 配置：成功
C++ Stub 构建：成功
本地白名单加载：成功
dlopen/ctypes 导出调用结果：dl2-player-shader-runtime-stub/0.1 offline-safe
完整测试：68 tests OK
```

运行宿主：

```text
set PYTHONPATH=D:/workplace2/DL2/shader_runtime
python D:/workplace2/DL2/shader_runtime/src/runtime_stub_host.py D:/workplace2/DL2/shader_runtime/build_stub/Debug/dl2_player_shader_runtime_stub.dll
```

该版本只验证本地 Stub 的 PE 架构、白名单路径、SHA-256 校验和版本导出调用。它不会被游戏加载，不访问游戏进程，不写游戏内存，也不实现材质覆盖。

同时，候选函数报告已经加入字节级局部控制流提示：

- 基本块 leader；
- 内部/外部相对跳转；
- 函数范围内的 `call_rel32`、`jmp_rel8` 和条件短跳；
- 仍然不执行完整反汇编，不推导调用约定，不生成 Hook。

## DX11 候选函数只读指纹

新增 `src/candidate_fingerprint.py`，对已经映射到 `.text` 的候选函数保存可重复比较的字节指纹：

- 记录函数 RVA 和原始文件偏移范围；
- 记录函数字节 SHA-256；
- 记录函数范围内发现的相对 CALL/JMP 字节目标；
- 对未映射节点输出 `unmapped_or_invalid`，不伪造指纹；
- 不生成 Hook 签名，不推导运行时地址，不修改模块。

报告：`report/dx11_candidate_fingerprints.json`

当前 `rd3d11_x64_rwdi.dll` 的两个已映射候选：

```text
RVA 351424-351804：380 bytes，SHA-256=60d98b73bf193f91d7db2c4cd369f595e968b912e2a178e33fbb078c29f7597b
RVA 441968-442015：47 bytes，SHA-256=34d86c64ec4866e38cc363e87fe40a543ebd4cd0285c3e08c6c3571a491feff5
```

第一个候选的函数范围内发现一个 `jmp_rel8`，第二个没有发现相对 CALL/JMP。该结果只能用于版本漂移检测和人工反汇编定位，不能作为 Hook 地址或材质绑定结论。

## 下一阶段边界

后续若继续开发原生 Hook，必须先完成：

1. 确认当前游戏可执行文件版本与渲染后端（DX11/DX12）；
2. 通过只读诊断找到材质创建/绑定/绘制提交位置；
3. 证明玩家资源命中是唯一的，而不是 NPC 共享材质；
4. 先实现日志/计数，不改常量；
5. 再实现可关闭的 Fresnel、roughness、AO、Base Color 参数覆盖；
6. 最后才评估 toon ramp 或 outline；
7. 每次版本变化都要求重新扫描签名，失败时回退到原版材质。

当前不能声称已经实现“游戏内独立 Shader”。DL2 的 `runtime_dx11.sdb` 目前只能离线读取/导出，不能靠普通 `.pak/.rpack` 创建新的 Shader；真正的玩家专用渲染分支仍需要经过版本验证的原生运行时插件。
