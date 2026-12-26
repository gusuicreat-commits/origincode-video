"""Select a local Chromium build and inspect DXGI without changing global GPU settings."""
from pathlib import Path
import os
import shutil
import subprocess
import sys


def chromium():
    explicit = os.environ.get('ORIGINCODE_BROWSER')
    if explicit:
        exe = Path(explicit).expanduser()
        if not exe.is_file() or not exe.is_absolute():
            raise ValueError('ORIGINCODE_BROWSER 请指向本机 Chrome 或 Edge 可执行文件的绝对路径')
        return exe
    if sys.platform == 'win32':
        candidates = [Path(root)/relative for relative in (
            'Google/Chrome/Application/chrome.exe', 'Microsoft/Edge/Application/msedge.exe')
            for root in (os.environ.get('ProgramW6432'), os.environ.get('ProgramFiles'),
                         os.environ.get('ProgramFiles(x86)'), os.environ.get('LOCALAPPDATA')) if root]
    elif sys.platform == 'darwin':
        candidates = [root/f'{app}.app/Contents/MacOS/{app}' for app in
                      ('Google Chrome', 'Microsoft Edge', 'Chromium')
                      for root in (Path('/Applications'), Path.home()/'Applications')]
    else:
        candidates = []
    return next((p for p in candidates if p.is_file()), None)


def adapters():
    if sys.platform != 'win32':
        return []
    import ctypes as c
    from uuid import UUID

    class Desc(c.Structure):
        # DXGI_ADAPTER_DESC, including the boot-specific adapter LUID.
        _fields_ = [('label', c.c_wchar * 128), ('vendor', c.c_uint32),
                    ('device', c.c_uint32), ('subsys', c.c_uint32), ('revision', c.c_uint32),
                    ('vram', c.c_size_t), ('system', c.c_size_t), ('shared', c.c_size_t),
                    ('low', c.c_uint32), ('high', c.c_int32)]

    def invoke(obj, slot, *args):
        table = c.cast(obj, c.POINTER(c.POINTER(c.c_void_p))).contents
        return c.WINFUNCTYPE(c.c_long, c.c_void_p, *args)(table[slot])

    factory = c.c_void_p()
    iid = c.create_string_buffer(UUID('7b7166ec-21c7-44ae-b21a-c9ae321ae369').bytes_le)
    if c.WinDLL('dxgi').CreateDXGIFactory(iid, c.byref(factory)):
        return []
    result = []
    try:
        for i in range(32):
            adapter = c.c_void_p()
            if invoke(factory, 7, c.c_uint32, c.POINTER(c.c_void_p))(factory, i, c.byref(adapter)):
                break
            try:
                d = Desc()
                if invoke(adapter, 8, c.POINTER(Desc))(adapter, c.byref(d)) == 0 and d.vendor != 0x1414:
                    result.append((d.label, d.vram, f'{d.high},{d.low}'))
            finally:
                invoke(adapter, 2)(adapter)
    finally:
        invoke(factory, 2)(factory)
    return result


def gpu():
    required = os.environ.get('ORIGINCODE_GPU', '').strip()
    if sys.platform != 'win32':
        return '', required
    if shutil.which('nvidia-smi'):
        try:
            result = subprocess.run(['nvidia-smi', '--query-gpu=name,utilization.gpu,memory.used,memory.total',
                                     '--format=csv,noheader'], capture_output=True, timeout=8)
            if not result.returncode:
                print('显卡、负载、已用和总显存：', result.stdout.decode('utf-8', 'replace').strip(), flush=True)
        except (OSError, subprocess.TimeoutExpired):
            pass
    available = adapters()
    matches = [a for a in available if required.lower() in a[0].lower()]
    if not matches:
        if required:
            raise ValueError('未找到指定显卡 '+required+'。可用设备：'+', '.join(a[0] for a in available))
        return '', ''
    label, _, luid = max(matches, key=lambda a: a[1])
    print('DXGI 选择', label, 'LUID', luid, flush=True)
    return luid, required


def select(engine):
    if sys.platform not in ('darwin', 'win32'):
        raise ValueError('当前支持 Windows 和 macOS')
    if engine == 'classic' and sys.platform != 'darwin':
        raise ValueError('classic 仅供 Mac 复现原苹方版，Windows 请用默认引擎。')
    browser = chromium() if engine != 'classic' else None
    if browser:
        major, minor = map(int, subprocess.check_output(['node','-p','process.versions.node']).split(b'.')[:2])
        if (major, minor) < (22, 15):
            raise ValueError('请使用 Node.js 22.15 或更新版本')
        luid, required = gpu()
        return ('chromium', str(browser), luid, required)
    if engine == 'chromium' or sys.platform == 'win32':
        raise ValueError('未找到 Chrome 或 Edge。请安装浏览器，或用 ORIGINCODE_BROWSER 指明可执行文件。')
    if not shutil.which('swiftc'):
        raise ValueError('请安装 Chrome 或 Edge，或在 Mac 安装 Swift 命令行工具。')
    return ('webkit', 'classic' if engine == 'classic' else 'shared')
