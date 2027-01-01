# DL2 玩家装配运行时证据报告

## 结论

本轮完成了对现有运行日志、Mod 菜单配置和关键 PE 模块的只读核对。结果足以确认 **Mod 加载链和 DX11 后端**，也确认 `DL2ModsMenu` 的第三方设置文件格式；但仍不足以确认玩家装配重建函数、套装状态回调或模型资源选择 Hook，因此没有生成可注入 Hook，也没有重新部署游戏文件。

## 已确认的运行时事实

来源：

- `E:/SteamLibrary/steamapps/common/Dying Light 2/ph/work/bin/x64/GiveMeEverything/GiveMeEverything.log`
- `E:/SteamLibrary/steamapps/common/Dying Light 2/ph/work/bin/x64/DL2ModsMenu.log`

1. `GiveMeEverything 1.6.0` 已加载。
2. `DL2ModsMenu 0.9.0` 通过 `hid.dll` 加载，日志记录 `CreateGame swap state 1`。
3. `DL2ModsMenu` 解析了 `6/6 anchors`，取得 `IGame` 指针，并识别 engine/gamedll build。
4. 日志确认 `gamedll_ph_x64_rwdi.dll`、`engine_x64_rwdi.dll`、`rd3d11_x64_rwdi.dll` 与 `runtime_dx11.dll` 已加载。
5. 日志明确记录：`first present drawn with DirectX 11`，因此该次运行的渲染后端已确认是 DX11。
6. `DL2ModsMenu` 识别到 `data2.pak`、`data3.pak`、`data7.pak` 为 Mod PAK，并记录 `clashes=0`。
7. `DL2ModsMenu` 的 `settings` 文件桥接格式已由现有 `DL2StackSize.modsmenu.json` 及测试 fixture 证实：`schema`、`id`、`title`、`dll`、`file`、`section`、`settings`，支持 `toggle`、`choice`、`slider`、`apply` 等字段。

## 与玩家装配相关的线索

日志出现了 `PlayerState`、inventory event、player-state variable metadata、resource-system anchors，以及 engine 导出的 `CModelMetadata` / `CSkeletonMetadata` / `CMeshResource` / `CMaterialsList` 等名称。这些可以作为后续人工反汇编和版本对照的索引，但它们不等于已验证的装配回调：

- `player_assembly_callback_verified`: `false`
- `outfit_state_callback_verified`: `false`
- `resource_selection_hook_verified`: `false`
- `DL2ModsMenu_model_switch_callback_abi_verified`: `false`

当前只确认了菜单的通用设置 ABI，不确认菜单允许第三方 DLL 直接注册“模型切换回调”。因此 `DL2CommunityModels.ini` 目前仍是配置桥接层，不能声称已实现游戏内动态切换。

## 加载链核对

```text
hid.dll proxy
  -> DL2ModsMenu.dll
  -> GiveMeEverythingDyingLight2.asi
  -> 游戏 CreateGame / IGame
  -> engine_x64_rwdi.dll + gamedll_ph_x64_rwdi.dll
  -> DX11: runtime_dx11.dll + rd3d11_x64_rwdi.dll
  -> data#.pak 资源扫描
```

注意：日志还记录了 `DL2ModsMenu.dll+0xBF80` 的一次访问异常，随后菜单继续运行并完成渲染准备。这说明加载链存在已记录的异常路径，不能把菜单当前稳定性当作模型切换 ABI 已经可靠的证明。

## 当前安全结论

```json
{
  "runtime_backend": "DX11 confirmed for the recorded run",
  "player_assembly_hook": false,
  "outfit_callback": false,
  "resource_selection_hook": false,
  "package_allowed": false,
  "memory_write": false,
  "game_files_modified": false
}
```

仍然禁止：

- 根据 `PlayerState` 偏移、anchor 偏移或导出名猜测装配 Hook；
- 把 `CreateRenderer`、`CMeshResource`、`CModelMetadata` 等名称直接当作模型切换入口；
- 继续批量改写所有 `player_outfit_*`；
- 全局隐藏原版手、手套、护腕或前臂；
- 在没有唯一特征码、调用约定、对象布局、失败回退和卸载路径前注入 DLL 或写内存。

## 下一阶段允许的工作

1. 在已确认 DX11 的范围内，对 `gamedll_ph_x64_rwdi.dll` 和 `engine_x64_rwdi.dll` 做版本锁定的人工反汇编索引，优先围绕日志中的 `CreateGame`、resource-system anchors、`CModelMetadata`、`CSkeletonMetadata`、`CMeshResource` 和 `PlayerState` 线索。
2. 只做日志/计数型观察，不改变资源选择，不写内存。
3. 若能验证“读取当前 outfit/model 状态”和“触发玩家装配重建”是同一版本下的稳定入口，才把现有状态机接入；否则保持 `native_equipment` fail-closed。
4. 菜单侧先采用已证实的 `.modsmenu.json + .ini` 设置契约，不伪造第三方 DLL 回调 ABI。

报告 JSON：`D:/workplace2/DL2/shader_runtime/report/player_assembly_evidence.json`
