# 模型装配调用点函数边界证据

## 分析对象

```text
E:/SteamLibrary/steamapps/common/Dying Light 2/ph/work/bin/x64/engine_x64_rwdi.dll
```

对前一阶段找到的三个静态调用点提取了 PE `RUNTIME_FUNCTION` 边界和 128 字节附近的相对 CALL/JMP 字节窗口。

## 结果

### 调用点 0x4D4C13

落在函数范围：

```text
0x4D490E - 0x4D4F7F
```

同一函数附近还能看到静态 CALL 目标：

```text
0xBB4500
0xB8AE50
0x158680
0x158880
```

该函数同时包含 `ApplyModelSlotMesh` 调用，说明它可能是一个较完整的槽位网格处理流程，而不是单条转发跳板。但当前无法从字节窗口判断参数语义或调用者身份。

### 调用点 0x4D4F68

落在同一函数范围：

```text
0x4D490E - 0x4D4F7F
```

附近静态 CALL 目标：

```text
0x6E55E0
0x6F50C0
```

`LoadMeshAsync` 和 `ApplyModelSlotMesh` 在同一个函数范围内出现，说明该函数可能负责一段异步/同步槽位网格处理流程。仍不能证明它是玩家专用路径。

### 调用点 0x518C45

PE `RUNTIME_FUNCTION` 表显示其落在非常短的范围：

```text
0x518C44 - 0x518C49
```

该范围只有 5 字节，且调用点正好位于边界附近；这更像异常处理/跳板/尾调用相关的短函数表项，不能把它解释为完整装配函数。附近出现多个跳转和调用目标，包括：

```text
0x103AE00
0x515370
0x10DC2E0
0x10DC830
```

这个调用点暂时降级为低置信度静态线索，不适合作为后续观察点。

## 当前分类结论

```json
{
  "0x4D4C13": "medium_static_slot_mesh_processing_candidate",
  "0x4D4F68": "medium_static_async_slot_mesh_processing_candidate",
  "0x518C45": "low_confidence_boundary_or_thunk_candidate",
  "player_path_verified": false,
  "npc_path_excluded": false,
  "preload_path_excluded": false,
  "hook_allowed": false
}
```

## 仍未解决的问题

- 没有完整反汇编语义；
- 没有证明调用函数接收玩家实体；
- 没有确认槽位对象的实际布局；
- 没有确认调用发生在套装切换；
- 没有确认线程上下文和异步生命周期；
- 没有找到读取 active outfit 的稳定回调；
- 没有找到装配重建完成回调。

## 下一步

继续以 `0x4D490E-0x4D4F7F` 为主要研究范围，做更严格的静态字节控制流分段和导出目标交叉匹配；优先判断其内部调用目标是否能映射到 `CModelObject`、`CModelSlot`、`CModelOutfitManager` 或玩家实体相关导出。仍只生成证据，不生成 Hook 或注入实现。
