#include <windows.h>

namespace {
constexpr char kRuntimeStubVersion[] = "dl2-player-shader-runtime-stub/0.1 offline-safe";
}

extern "C" __declspec(dllexport) const char* dl2_runtime_stub_version() noexcept {
    return kRuntimeStubVersion;
}

BOOL WINAPI DllMain(HINSTANCE, DWORD, LPVOID) {
    return TRUE;
}
