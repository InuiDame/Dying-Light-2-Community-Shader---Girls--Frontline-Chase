# engine_x64 模型装配导出地址索引

## 重要边界

以下 RVA 来自已锁定文件的 PE 导出表，只用于版本指纹、人工反汇编定位和后续调用关系分析。它们**不是已验证 Hook 地址**，也没有推导调用约定、对象布局、线程上下文或玩家装配语义。

文件：

```text
E:/SteamLibrary/steamapps/common/Dying Light 2/ph/work/bin/x64/engine_x64_rwdi.dll
```

完整 JSON：

```text
D:/workplace2/DL2/shader_runtime/report/engine_model_export_address_index.json
```

## 关键静态索引

| 导出名称 | RVA | 说明 |
|---|---:|---|
| `GetAllPlayerEntities@IGame` | `0x156600` | 玩家实体枚举导出名；未验证对象返回值 |
| `CModelObject::GetMeshName` | `0x15AB70` | 模型对象查询名称 |
| `CModelObject::LoadMesh(string)` | `0x6B37D0` | 模型对象加载接口名称 |
| `CModelObject::LoadMesh(bool)` | `0x6B3B20` | 模型对象加载接口名称 |
| `CModelOutfitManager::itemByName` | `0xBBE010` | 套装数据查询名称 |
| `CModelOutfitManager::loadFromFile` | `0xBC0AE0` | 套装数据文件加载名称 |
| `CoSkinnedMesh::ApplyModelSlotMesh` | `0x4D4010` | 槽位网格应用名称 |
| `CoSkinnedMesh::ApplyModelSlotMeshMaterials` | `0x4D41D0` | 槽位材质应用名称 |
| `CoSkinnedMesh::GetMeshNameOnModelSlot` | `0x4E8F00` | 槽位网格名称查询 |
| `CoSkinnedMesh::GetModelSlotByCode` | `0x4EA250` | 通过槽位代码查询槽位 |
| `CoSkinnedMesh::LoadMeshAsync` | `0x4F5400` | 异步槽位网格加载名称 |

## 解释

这一轮的价值是把后续人工反汇编范围从整个 42 MB 引擎缩小到模型/槽位相关的导出函数边界。下一步需要验证：

1. `ApplyModelSlotMesh` 的调用者是否来自玩家实体，而不是编辑器/调试路径；
2. `ApplyModelSlotMesh` 是否在套装切换时调用，而不是只在初始化或资源预加载时调用；
3. `GetAllPlayerEntities` 返回对象如何关联到 `CoSkinnedMesh`；
4. `CModelOutfitManager` 的数据是否流入当前玩家的 `CModelSlot`；
5. 是否存在可安全记录的日志/计数观察点。

在上述问题确认前，仍不得：

- 使用这些 RVA 进行 inline hook；
- 根据 RVA 生成 DLL 注入器；
- 写入玩家装配对象；
- 切换或替换 `player_outfit_*`；
- 宣称已经实现动态模型菜单。

当前运行时安全状态保持：

```json
{
  "runtime_backend": "DX11 confirmed for recorded run",
  "hook_addresses_verified": false,
  "package_allowed": false,
  "memory_write": false
}
```
