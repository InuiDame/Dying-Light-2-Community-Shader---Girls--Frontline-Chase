# 玩家套装事件字符串引用报告

## 扫描对象

```text
E:/SteamLibrary/steamapps/common/Dying Light 2/ph/work/bin/x64/gamedll_ph_x64_rwdi.dll
```

目标字符串共找到 27 个，重点包括：

```text
PlayersOutfitAppearanceChanged
m_PlayerAppearanceId
m_PlayerOutfitParts
m_AppearanceItem
m_OutfitParts
m_CanShowOutfit
EOutfitPartSlot
```

## 结果

在 `.text` 区域中使用保守的 x64 RIP-relative `LEA/MOV`（仅 `48 8D 0D` / `48 8B 0D`）模式扫描：

```text
目标字符串：27
静态引用命中：0
```

## 解释

零命中不等于字符串没有被代码使用，原因可能包括：

- 编译器使用了不同寄存器前缀或不同指令形式；
- 字符串通过 RTTI/注册表/反射系统间接访问；
- 目标名称用于序列化或元数据而非直接代码常量引用；
- 引用位于跳转表、地址表或非 `.text` 数据结构；
- 当前扫描器只覆盖极少数 RIP-relative 指令形式。

因此不能由零命中推断事件不存在，也不能据此生成 Hook。

## 当前结论

```json
{
  "appearance_event_name_present": true,
  "direct_conservative_text_reference_found": false,
  "active_outfit_reader_verified": false,
  "assembly_rebuild_verified": false,
  "hook_allowed": false,
  "package_allowed": false
}
```

下一步应转向：

1. 对字符串所在 `.rdata`/数据区查找指针表和邻近 RTTI 注册结构；
2. 扩展为只读的通用 x64 RIP-relative `LEA/MOV` 寄存器形式索引，但仍不做完整反汇编；
3. 交叉比对 `PlayersOutfitAppearanceChanged` 与 `m_PlayerAppearanceId` 的邻近数据结构；
4. 继续区分序列化字段、UI 预览字段和实际玩家运行时事件。
