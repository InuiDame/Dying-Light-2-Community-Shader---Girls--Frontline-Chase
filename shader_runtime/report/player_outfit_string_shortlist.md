# 玩家套装状态字符串短名单

从 `gamedll_ph_x64_rwdi.dll` 的只读字符串扫描中筛出以下高价值名称：

- `EOutfitPartSlot::TYPE`（文件偏移 `0x253B8C8`）
- `m_PlayerAppearanceId`（文件偏移 `0x2541CA0`）
- `m_PlayerOutfitParts`（文件偏移 `0x2541CB8`）
- `m_AppearanceItem`（文件偏移 `0x2546990`）
- `m_OutfitParts`（文件偏移 `0x25474C0`）
- `m_CanShowOutfit`（文件偏移 `0x2547510`）
- `PlayersOutfitAppearanceChanged`（文件偏移 `0x2552F50`）
- `EquipmentSlotsCount`（文件偏移 `0x25A0938`）
- `VisibleEquipmentSlotsCount`（文件偏移 `0x25A0950`）
- `RestrictedEquipmentSlotsCount`（文件偏移 `0x25A09D0`）
- `StorageEquipmentSlotsCount`（文件偏移 `0x25A0BA0`）
- `TowerRaidEquipmentSlotsCount`（文件偏移 `0x25AC888`）
- `SurvivorMissionsEquipmentSlotsCount`（文件偏移 `0x25AC8E8`）
- `EOutfitPartSlot`（文件偏移 `0x269C4B8`）
- `CActionGetEnumEOutfitPartSlot`（文件偏移 `0x27BFCA0`）
- `Set enum EOutfitPartSlot`（文件偏移 `0x27BFF48`）
- `CActionSetEnumEOutfitPartSlot`（文件偏移 `0x27BFF68`）
- `Switch on Enum [EOutfitPartSlot]`（文件偏移 `0x27C03F0`）
- `CActionSwitchEnumEOutfitPartSlot`（文件偏移 `0x27C0418`）
- `.?AV?$CRTTIFieldEnumNative@W4TYPE@EOutfitPartSlot@@H@@`（文件偏移 `0x3312870`）
- `.?AV?$CRTTIFieldEnumNativeScript@W4TYPE@EOutfitPartSlot@@H@@`（文件偏移 `0x338D7F0`）
- `.?AV?$EnumPropertyBuilder@W4TYPE@EOutfitPartSlot@@@cbs@@`（文件偏移 `0x33F4340`）
- `.?AV?$PropertyInOut@W4TYPE@EOutfitPartSlot@@@prop@cbs@@`（文件偏移 `0x33F4390`）
- `.?AV?$PropertyBase@W4TYPE@EOutfitPartSlot@@V?$PropertyInOut@W4TYPE@EOutfitPartSlot@@@prop@cbs@@$00$00$0A@@prop_internals@cbs@@`（文件偏移 `0x33F43E0`）
- `.?AV?$PropertyTyped@W4TYPE@EOutfitPartSlot@@@prop_internals@cbs@@`（文件偏移 `0x33F4470`）
- `.?AV?$PropertyBinding@W4TYPE@EOutfitPartSlot@@$00@prop_internals@cbs@@`（文件偏移 `0x33F44D0`）
- `.?AV?$CallbackPropertyInOut@W4TYPE@EOutfitPartSlot@@@prop@cbs@@`（文件偏移 `0x33F4530`）
- `.?AV?$PropertyBase@W4TYPE@EOutfitPartSlot@@V?$CallbackPropertyInOut@W4TYPE@EOutfitPartSlot@@@prop@cbs@@$00$00$00@prop_internals@cbs@@`（文件偏移 `0x33F4580`）
- `.?AV?$IRTTIEnumerationTyped@W4TYPE@EOutfitPartSlot@@@@`（文件偏移 `0x3401F50`）
- `.?AVCActionGetEnumEOutfitPartSlot@gui@@`（文件偏移 `0x3405EA8`）
- `.?AVCActionSetEnumEOutfitPartSlot@gui@@`（文件偏移 `0x3405EE0`）
- `.?AVCActionSwitchEnumEOutfitPartSlot@gui@@`（文件偏移 `0x3405F18`）
- `.?AV?$CRTTIEnumeration@W4TYPE@EOutfitPartSlot@@V?$CRTTIEnum@USEnumInfoStatic@@@@@@`（文件偏移 `0x34088D0`）

这些是 RTTI/序列化/事件/属性名称线索，不是函数地址或 Hook 证据。重点包括 `PlayersOutfitAppearanceChanged`、`m_PlayerAppearanceId`、`m_PlayerOutfitParts`、`m_AppearanceItem`、`m_OutfitParts`、`m_CanShowOutfit` 和 `EOutfitPartSlot`。
