# 模型装配反向调用者证据

## 结果摘要

对 engine_x64_rwdi.dll 的 `.text` 做了精确相对 CALL/JMP 反向索引，围绕前面发现的内部目标收集调用者：

```json
{
  "total": 62,
  "slot_handler_direct": 0,
  "slot_tag_callers": 30,
  "debug_model_callers": 22,
  "no_hook_claim": true
}
```

## 关键结论

1. `0x4D490E-0x4D4F7F` 这个函数范围没有被其它静态 CALL/JMP 直接命中为 `slot_handler`。这意味着当前字节级扫描没有找到明确的更高层调用者，不能凭该范围恢复玩家实体路径。
2. `CModelSlot::slotTags` 相关目标有 30 个静态调用者，说明槽位标签是通用模型系统使用的数据接口，不能等同于 active outfit 状态。
3. `DebugPanel::ModelItem::model` 相关目标有 22 个静态调用者，进一步证明模型系统中存在显式 DebugPanel 路径；任何靠近该符号的调用都必须排除调试/编辑器误判。
4. 之前的三个 `ApplyModelSlotMesh` / `LoadMeshAsync` 精确调用点仍然只证明槽位网格处理调用存在，不证明玩家专属装配。

## 当前可信度

```json
{
  "player_assembly_path": "unverified",
  "generic_model_system": "confirmed_as_likely",
  "debug_panel_path": "present",
  "active_outfit_reader": "unverified",
  "assembly_rebuild_callback": "unverified",
  "hook_allowed": false
}
```

## 安全边界

该报告只读取已存在 DLL 的文件字节和 PE 表：

- 没有加载 DLL；
- 没有启动或打开游戏进程；
- 没有扫描内存；
- 没有写内存；
- 没有生成 Hook 签名；
- 没有生成注入 DLL。

完整报告：

```text
D:/workplace2/DL2/shader_runtime/report/engine_model_reverse_callers.json
```
