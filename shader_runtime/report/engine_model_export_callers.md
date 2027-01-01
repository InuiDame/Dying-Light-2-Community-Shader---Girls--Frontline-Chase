# 模型装配导出直接调用者证据

## 结果

对已锁定版本的 `engine_x64_rwdi.dll` 做了保守的 `.text` 相对 `CALL/JMP` 扫描，只保留能精确落到目标导出 RVA 的调用点。

发现 3 个与槽位网格方法精确对应的静态 CALL：

| 调用者 RVA | 指令 | 目标 |
|---:|---|---|
| `0x4D4C13` | `E8 38 02 00 00` | `CoSkinnedMesh::ApplyModelSlotMesh` (`0x4D4010`) |
| `0x4D4F68` | `E8 D3 12 02 00` | `CoSkinnedMesh::LoadMeshAsync` (`0x4F5400`) |
| `0x518C45` | `E8 86 BA FB FF` | `CoSkinnedMesh::ApplyModelSlotMesh` (`0x4D4010`) |

另外，`CModelFile::LoadFromFile` 有 3 个精确调用者，但它们只证明模型文件读取链存在，暂时无法证明与玩家装配相关。

## 当前解释

这 3 个 CALL 证明 `ApplyModelSlotMesh` 和 `LoadMeshAsync` 在引擎 `.text` 中存在静态调用者，说明导出名不是孤立符号；但仍然不能回答：

- 调用者属于玩家、NPC、预加载还是编辑器路径；
- 是否在 outfit 切换时执行；
- 第三个参数/槽位对象的实际布局；
- 是否安全在这些调用者处记录状态；
- 是否存在递归、异步线程或资源加载生命周期限制。

因此它们仍是**人工反汇编优先级索引**，不是 Hook 地址，也没有生成注入实现。

## 下一步建议

1. 以 `0x4D4C13`、`0x4D4F68`、`0x518C45` 为中心读取函数边界和调用前后的寄存器/参数流；
2. 比对两个 `ApplyModelSlotMesh` 调用者是否属于不同模型路径；
3. 检查 `LoadMeshAsync` 调用前是否出现槽位代码、模型名或 outfit 数据引用；
4. 仅在确认调用者来自玩家装配并且可证明失败回退后，增加日志/计数观察；
5. 继续禁止写内存和改变资源选择。

完整 JSON：

```text
D:/workplace2/DL2/shader_runtime/report/engine_model_export_callers.json
```
