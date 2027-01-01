# 模型装配导出证据短名单

## 范围

目标模块：

```text
E:/SteamLibrary/steamapps/common/Dying Light 2/ph/work/bin/x64/engine_x64_rwdi.dll
```

该模块 SHA-256 已记录于 `player_assembly_evidence.json`。本文件只整理导出名称，不能证明任何函数的内部语义、调用约定、对象布局、运行时命中或可 Hook 性。

## 最有价值的离线索引类别

### 玩家对象索引

```text
GetAllPlayerEntities@IGame
```

这是玩家实体枚举的导出名线索，但不是装配回调，也不能据此读取游戏进程。

### 模型对象与槽位

```text
CModelObject
CModelManager
CModelSlot
CModelPreset
CModelPresetSlot
CModelMetadata
CSkeletonMetadata
CMeshResource
```

### Skinned Mesh 资源装配线索

```text
CoSkinnedMesh::ApplyModelSlotMesh
CoSkinnedMesh::ApplyModelSlotMeshMaterials
CoSkinnedMesh::GetModelSlotByCode
CoSkinnedMesh::GetModelSlotsWithMaterialName
CoSkinnedMesh::GetModelSlotsWithMeshName
CoSkinnedMesh::GetModelSlotsWithTags
CoSkinnedMesh::GetMeshNameOnModelSlot
CoSkinnedMesh::IsMeshSetOnModelSlot
CoSkinnedMesh::IsMeshVisibleOnModelSlot
CoSkinnedMesh::LoadMesh
CoSkinnedMesh::LoadMeshAsync
CoSkinnedMesh::ClearSlotMaterialReplacements
CoSkinnedMesh::AddSlotMaterialReplacement
```

这些名称比渲染模块里的 `CreateRenderer` 更接近玩家模型装配路径，但当前仍只是导出名证据。尤其不能直接把 `ApplyModelSlotMesh` 当作实际玩家装配切换入口。

### 模型对象可观察线索

```text
CModelObject::GetMeshName
CModelObject::GetMeshNameConst
CModelObject::GetSkinName
CModelObject::GetSkinNameConst
CModelObject::GetElements
CModelObject::GetAnimBind
CModelObject::GetAnimBindInternal
CModelObject::FindMeshElement
CModelObject::FindElementOrBoneElement
CModelObject::HideElement
CModelObject::InitializeMesh
CModelObject::LoadMesh
CModelObject::AnimReInit
CModelObject::ForceUpdateAnimations
```

这些可以作为后续人工反汇编和调用关系验证的名称索引；不允许直接生成地址或注入代码。

### 套装数据管理线索

```text
CModelOutfitManager::loadFromFile
CModelOutfitManager::itemByName
CModelOutfitManager::itemExists
CModelOutfitManager::itemsRefs
CModelOutfitManager::itemsRefsByGroup
CModelOutfitManager::groupByName
CModelOutfitManager::groupExists
CModelOutfitManager::outfitPartSlots
CModelOutfitManager::mostRecentItem
```

这些名称看起来更接近“套装定义数据管理”，不等于“当前玩家 active outfit 状态”。这是数据层与运行时装配层的区分，后续必须保持。

## 当前判断

```json
{
  "model_data_exports": "present",
  "skinned_mesh_slot_exports": "present",
  "outfit_data_manager_exports": "present",
  "verified_active_outfit_reader": false,
  "verified_player_assembly_rebuild": false,
  "verified_resource_selection_hook": false,
  "hook_addresses": [],
  "package_allowed": false
}
```

## 下一步人工验证顺序

1. 以 `CoSkinnedMesh::ApplyModelSlotMesh`、`ApplyModelSlotMeshMaterials` 和 `LoadMeshAsync` 为静态函数边界索引；
2. 查找它们的调用者是否来自 `CModelObject` 或玩家实体路径，而不是编辑器/调试路径；
3. 查找 `CModelOutfitManager` 的数据读取结果是否流入玩家实体的 `CModelSlot`；
4. 只在调用者、对象布局和线程上下文均可验证后，设计日志/计数观察点；
5. 在验证前继续使用现有状态机，未知状态 fail-closed 到 `native_equipment`。

完整短名单：

```text
D:/workplace2/DL2/shader_runtime/report/engine_model_assembly_method_shortlist.txt
```
