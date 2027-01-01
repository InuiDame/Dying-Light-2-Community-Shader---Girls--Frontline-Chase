# Runtime signature evidence

此目录暂不存放可执行 Hook 特征码。只有在确认游戏版本、模块哈希、渲染后端和唯一命中位置后，才可新增签名文件。

每个签名必须记录：

- 游戏版本 / 可执行文件 SHA-256；
- 模块名与架构；
- 指令字节与通配符；
- 预期唯一命中数；
- 只读验证日志；
- 失配时的安全回退行为。

在这些证据齐全之前，`config/player_shader.json` 中的 runtime hook 必须保持关闭。
