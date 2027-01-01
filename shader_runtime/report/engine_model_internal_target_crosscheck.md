# 装配处理函数内部调用目标交叉核对

## 核对范围

重点范围：

```text
0x4D490E - 0x4D4F7F
```

这是同时包含 `ApplyModelSlotMesh` 和 `LoadMeshAsync` 静态调用的函数范围。

## 0x4D4C13 附近的内部目标

| 目标 RVA | 导出/函数表结果 | 结论 |
|---:|---|---|
| `0xBB4500` | 命中 RUNTIME_FUNCTION `0xBB4500-0xBB456A`；未命中当前筛选导出名称 | 已有完整函数边界，但语义未确认 |
| `0xB8AE50` | 命中 RUNTIME_FUNCTION `0xB8AE50-0xB8AE67`；未命中当前筛选导出名称 | 很短的内部函数，语义未确认 |
| `0x158680` | 导出别名：`CModelSlot::slotTags`；未命中 RUNTIME_FUNCTION | 模型槽位标签相关，可能是数据/折叠符号或异常表未覆盖 |
| `0x158880` | 导出别名：`DebugPanel::ModelItem::model`；未命中 RUNTIME_FUNCTION | DebugPanel 模型对象访问相关，不应视为玩家路径 |

该窗口中最有价值的静态线索是 `CModelSlot::slotTags`，说明调用者确实触及槽位标签数据；但由于另一处命中 `DebugPanel::ModelItem::model`，不能据此判定是玩家专用装配路径。

## 0x4D4F68 附近的内部目标

| 目标 RVA | 导出/函数表结果 | 结论 |
|---:|---|---|
| `0x6E55E0` | 未命中导出，也未命中当前 RUNTIME_FUNCTION | 保持未映射内部目标 |
| `0x6F50C0` | 命中 RUNTIME_FUNCTION `0x6F50C0-0x6F5130`；未命中当前筛选导出名称 | 有完整函数边界，但语义未确认 |

## 当前分类

```json
{
  "slot_tag_signal": true,
  "debug_panel_signal": true,
  "player_specific_path": false,
  "npc_path_excluded": false,
  "preload_path_excluded": false,
  "assembly_rebuild_verified": false,
  "outfit_state_reader_verified": false,
  "hook_allowed": false
}
```

## 结论

本轮没有找到足以证明“玩家套装切换 -> 槽位网格应用”的完整静态链。反而在同一函数附近发现 `DebugPanel::ModelItem::model` 相关导出线索，因此必须防止把编辑器/调试模型处理误判为玩家装配入口。

当前最可靠的下一步是继续对 `0x4D490E-0x4D4F7F` 做调用者上溯和数据流分类，同时寻找实际玩家实体调用链；不能直接在 `ApplyModelSlotMesh` 或该函数范围安装 Hook。
