# 消逝的光芒2社区着色器与少女前线模型适配框架

《消逝的光芒 2》社区着色器、材质配置与少女前线系列模型适配工程。项目目标是建立可复用的模型适配与运行时装配基础，而不是只服务于单个角色或单个模型。

## 项目定位

本仓库目前包含：

- 可复用的社区 PBR 配置与模型注册表；
- DL2 玩家材质/模型资源的离线审计工具；
- 少女前线系列模型的 FPP/TPP 适配脚本与姿态/握持验证输入；
- RPACK/PAK 资源处理工具的工程修改；
- DL2ModsMenu 设置桥接配置；
- 运行时装配状态机、只读适配器与 Hook 前置证据报告；
- DX11、PE、字符串、导出表和模型槽位装配的只读诊断工具。

## 当前状态

当前完成的是**离线安全原型与资源适配工程**，不是已完成的游戏内 Shader Hook。

已确认：

- 目标 DL2 运行记录使用 DX11；
- `DL2ModsMenu` 的加载链和 `.modsmenu.json + .ini` 设置契约；
- 少女前线模型 FPP/TPP 资源适配、握持动画输入和多轮离线验收；
- 模型优先适配原则：保留源模型比例，通过动画重定向适配 DL2，而不是把源模型强行拉成艾登比例；
- 米什缇模式/原生装备模式状态机；
- 玩家外观/套装相关运行时字符串和模型槽位静态证据。

尚未确认，因此默认关闭：

- 玩家 active outfit 的稳定读取回调；
- 玩家装配重建回调；
- 模型资源选择 Hook；
- `DL2ModsMenu` 第三方模型切换回调 ABI；
- 游戏内 GPU Shader Hook。

安全默认值：

```text
runtime_hook.enabled = false
allow_memory_write = false
package_allowed = false
unknown state -> native_equipment
```

## 目录

```text
shader_runtime/   社区着色器配置、模型切换状态机、离线诊断与报告
work/             米什缇模型适配、FPP/TPP 资源生成与姿态验证脚本
tools/            RPACK/PAK、Nightrunner 和网格处理工具
```

## 离线测试

Windows PowerShell 或 Git Bash：

```text
set PYTHONPATH=D:/workplace2/DL2/shader_runtime
python -m unittest discover -s D:/workplace2/DL2/shader_runtime/tests
```

当前回归结果：

```text
Ran 92 tests
OK
```

## 重要边界

本工程的诊断脚本只读取本地文件字节、PE 表、日志和配置，不会：

- 启动游戏；
- 打开或扫描游戏进程；
- 注入 DLL；
- 修改游戏内存；
- 自动部署游戏文件；
- 伪造未经验证的 Hook 地址。

任何未来运行时 Hook 都必须先完成版本锁定、唯一特征码验证、调用约定、对象布局、失败回退和卸载路径验证。

## 版权与来源

使用者应自行确认模型、纹理、游戏资源、工具和第三方依赖的授权范围，并遵守《消逝的光芒 2》及相关内容的使用条款。
