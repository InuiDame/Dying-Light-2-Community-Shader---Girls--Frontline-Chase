import re
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).parents[1]
CONFIG_PATH = PROJECT_ROOT / "config" / "player_shader.json"
CMAKE_PATH = PROJECT_ROOT / "CMakeLists.txt"
README_PATH = PROJECT_ROOT / "README.md"
COMPILE_CHECK_PATH = PROJECT_ROOT / "COMPILE_CHECK.md"
STUB_PATH = PROJECT_ROOT / "src" / "runtime_stub.cpp"


class RuntimeSafetyTests(unittest.TestCase):
    def test_player_shader_defaults_disable_hook_and_memory_write(self):
        import json

        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        runtime_hook = config["runtime_hook"]
        self.assertFalse(runtime_hook["enabled"])
        self.assertFalse(runtime_hook["allow_memory_write"])
        self.assertTrue(config["fallback"]["log_only"])
        self.assertTrue(config["fallback"]["keep_stock_material"])

    def test_cmake_runtime_stub_is_opt_in(self):
        cmake = CMAKE_PATH.read_text(encoding="utf-8")
        self.assertRegex(
            cmake,
            r'option\(\s*DL2_BUILD_RUNTIME_STUB\b[^\n]*\sOFF\s*\)',
            "native runtime stub must remain disabled by default",
        )

    def test_runtime_stub_has_no_process_or_memory_write_apis(self):
        if not STUB_PATH.exists():
            self.skipTest("runtime_stub.cpp is not present yet")
        source = STUB_PATH.read_text(encoding="utf-8")
        forbidden_apis = (
            "OpenProcess",
            "NtOpenProcess",
            "ZwOpenProcess",
            "CreateProcess",
            "ReadProcessMemory",
            "WriteProcessMemory",
            "VirtualAllocEx",
            "VirtualProtectEx",
            "CreateRemoteThread",
            "PROCESS_ALL_ACCESS",
            "PROCESS_VM_WRITE",
            "PROCESS_VM_OPERATION",
        )
        for api in forbidden_apis:
            self.assertIsNone(
                re.search(rf"\b{re.escape(api)}\b", source),
                f"runtime stub must not reference unsafe API: {api}",
            )

    def test_readme_documents_offline_only_safety_boundary(self):
        readme = README_PATH.read_text(encoding="utf-8")
        self.assertIn("不会启动游戏、不会打开游戏进程、不会注入 DLL、不会修改内存", readme)
        self.assertIn("默认关闭 runtime hook", readme)
        self.assertIn("默认禁止内存写入", readme)

    def test_compile_check_documents_safe_stub_build_boundary(self):
        compile_check = COMPILE_CHECK_PATH.read_text(encoding="utf-8")
        self.assertIn("DL2_BUILD_RUNTIME_STUB", compile_check)
        self.assertIn("默认不会构建 DLL", compile_check)
        self.assertIn("不会启动游戏、打开游戏进程或注入模块", compile_check)
        self.assertIn("python -m unittest discover -s tests", compile_check)


if __name__ == "__main__":
    unittest.main()
