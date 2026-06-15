"""
window_launcher.py —— 单窗口启动器（非阻塞版）
从 config.json 读取手势对应的应用配置，启动并控制单个窗口。
启动应用后立即返回，通过 process_pending() 在主循环中轮询窗口就绪状态。
"""
import win32api
import win32con
import win32gui
import time
import json
import subprocess
import ctypes
from screeninfo import get_monitors
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

class configLoader:
    """配置文件加载器"""
    def __init__(self, filepath=os.path.join(BASE_DIR, 'config.json')):
        self.filepath = filepath
        with open(self.filepath, 'r', encoding='utf-8') as file:
            self.data = json.load(file)
        self.templateIndex = None

    def set_template(self, index):
        if str(index) not in self.data and index != 0:
            raise ValueError(f"配置中不存在模板/手势: {index}")
        self.templateIndex = str(index) if index != 0 else 0

    def get_template_list(self):
        return list(self.data.keys())

    def get_app_list(self):
        template_key = f'template{self.templateIndex}' if isinstance(self.templateIndex, int) else self.templateIndex
        return list(self.data[template_key].keys())

    def get_app_info(self, app_name):
        template_key = f'template{self.templateIndex}' if isinstance(self.templateIndex, int) else self.templateIndex
        return self.data[template_key][app_name]

class windowManager:
    """窗口管理器（非阻塞版本）"""
    def __init__(self, name, title_contains, title_uncontains, path,
                 arguments=[], run_as_admin=False, wait_time=5000):
        print("===============================")
        print(f"初始化窗口管理器，目标窗口名称：{name}")
        self.name = name
        self.title_contains = title_contains
        self.title_uncontains = title_uncontains
        self.hwnd = None
        self.layout = None
        self.monitor = None
        self.launch_time = None
        self.wait_timeout = wait_time / 1000.0  # 转换为秒

        # 先查找已存在的窗口
        windows = self._find_windows(title_contains, title_uncontains)
        if windows:
            self.hwnd = windows[0]
            print(f"已找到目标窗口，句柄：{self.hwnd}")
        else:
            print("未找到目标窗口，尝试启动应用程序...")
            self._launch_application(path, arguments, admin=run_as_admin)
            self.launch_time = time.time()

    def _find_windows(self, title_contains, title_uncontains):
        windows = []
        def callback(hwnd, extra):
            if not win32gui.IsWindowVisible(hwnd):
                return True
            window_title = win32gui.GetWindowText(hwnd).lower()
            if not window_title:
                return True
            for keyword in title_contains:
                if keyword.lower() not in window_title:
                    return True
            for keyword in title_uncontains:
                if keyword.lower() in window_title:
                    return True
            windows.append(hwnd)
            return True
        win32gui.EnumWindows(callback, None)
        return windows

    def set_layout_info(self, layout, monitor):
        self.layout = layout
        self.monitor = monitor

    def try_acquire(self):
        """
        非阻塞尝试获取窗口句柄。
        返回:
            True  - 窗口句柄已就绪（新找到或原本就有）
            False - 尚未找到且未超时，需要继续等待
            None  - 已超时，应丢弃此任务
        """
        if self.hwnd:
            return True  # 已有句柄

        if self.launch_time is None:
            return False  # 尚未启动（不应出现）

        elapsed = time.time() - self.launch_time
        if elapsed > self.wait_timeout:
            print(f"等待窗口 '{self.name}' 超时（{self.wait_timeout:.0f}s），放弃")
            return None  # 超时

        # 尝试查找一次
        windows = self._find_windows(self.title_contains, self.title_uncontains)
        if windows:
            self.hwnd = windows[0]
            print(f"已找到目标窗口，句柄：{self.hwnd}（耗时 {elapsed:.2f}s）")
            return True

        return False  # 继续等待

    def is_ready(self):
        return self.hwnd is not None

    # ---------- 窗口控制方法 ----------
    def get_window_info(self):
        if not self.hwnd:
            print("无效的窗口句柄。")
            return
        title = win32gui.GetWindowText(self.hwnd)
        class_name = win32gui.GetClassName(self.hwnd)
        left, top, right, bottom = win32gui.GetWindowRect(self.hwnd)
        print(f"窗口标题: {title}")
        print(f"窗口类名: {class_name}")
        print(f"窗口位置: ({left}, {top})")
        print(f"窗口大小: ({right-left}x{bottom-top})")
        return {"title": title, "class_name": class_name,
                "position": (left, top), "size": (right-left, bottom-top)}

    def control_window(self, action):
        if not self.hwnd:
            print("无效的窗口句柄，无法控制窗口。")
            return False
        if action == 'show':
            win32gui.ShowWindow(self.hwnd, win32con.SW_SHOW)
        elif action == 'hide':
            win32gui.ShowWindow(self.hwnd, win32con.SW_HIDE)
        elif action == 'maximize':
            win32gui.ShowWindow(self.hwnd, win32con.SW_MAXIMIZE)
        elif action == 'minimize':
            win32gui.ShowWindow(self.hwnd, win32con.SW_MINIMIZE)
        elif action == 'upper':
            try:
                fg_thread = ctypes.windll.user32.GetWindowThreadProcessId(
                    ctypes.windll.user32.GetForegroundWindow(), None)
                tg_thread = ctypes.windll.user32.GetWindowThreadProcessId(self.hwnd, None)
                if fg_thread != tg_thread:
                    ctypes.windll.user32.AttachThreadInput(fg_thread, tg_thread, True)
                win32gui.ShowWindow(self.hwnd, win32con.SW_RESTORE)
                win32gui.SetWindowPos(self.hwnd, win32con.HWND_TOPMOST, 0, 0, 0, 0,
                                      win32con.SWP_NOMOVE | win32con.SWP_NOSIZE)
                win32gui.SetForegroundWindow(self.hwnd)
                win32gui.SetWindowPos(self.hwnd, win32con.HWND_NOTOPMOST, 0, 0, 0, 0,
                                      win32con.SWP_NOMOVE | win32con.SWP_NOSIZE)
                if fg_thread != tg_thread:
                    ctypes.windll.user32.AttachThreadInput(fg_thread, tg_thread, False)
                print("窗口已置于最前。")
            except Exception as e:
                print(f"置顶失败: {e}")
                return False
        elif action == 'restore':
            win32gui.ShowWindow(self.hwnd, win32con.SW_RESTORE)
        return True

    def move_window(self, x, y, width=1280, height=720):
        if not self.hwnd:
            return False
        win32gui.MoveWindow(self.hwnd, x, y, width, height, True)
        print(f"窗口已移动到 ({x}, {y}) 并调整大小为 ({width}x{height})。")
        return True

    def _launch_application(self, path, arguments=[], admin=False):
        cmd = [path] + arguments
        try:
            if admin:
                cmd_str = ' '.join([f'"{arg}"' if ' ' in arg else arg for arg in [path] + arguments])
                powershell_cmd = f'Start-Process "{path}" -ArgumentList \'{cmd_str[len(path)+1:]}\' -Verb RunAs'
                subprocess.Popen(['powershell', '-Command', powershell_cmd], shell=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            else:
                subprocess.Popen(cmd)
                print(f"应用程序已启动: {cmd}")
        except Exception as e:
            print(f"启动应用程序失败: {e}")

    def move_layout(self, layout, monitor):
        if layout == 'full':
            self.move_window(monitor.x, monitor.y)
            self.control_window('maximize')
        elif layout == 'upper_half':
            self.move_window(monitor.x, monitor.y, monitor.width, monitor.height // 2)
            self.control_window('show')
            self.control_window('upper')
        elif layout == 'lower_half':
            self.move_window(monitor.x, monitor.y + monitor.height // 2, monitor.width, monitor.height // 2)
            self.control_window('show')
            self.control_window('upper')
        elif layout == 'left_half':
            self.move_window(monitor.x, monitor.y, monitor.width // 2, monitor.height)
            self.control_window('show')
            self.control_window('upper')
        elif layout == 'right_half':
            self.move_window(monitor.x + monitor.width // 2, monitor.y, monitor.width // 2, monitor.height)
            self.control_window('show')
            self.control_window('upper')

    def apply_layout(self):
        """应用已设置的布局（由 process_pending 调用）"""
        if not self.hwnd or self.layout is None or self.monitor is None:
            return False
        self.control_window('show')
        self.control_window('upper')
        self.control_window('restore')
        self.move_layout(self.layout, self.monitor)
        return True


class windowLauncher:
    """单窗口启动器：非阻塞启动，主循环轮询"""
    def __init__(self, config_path=None):
        if config_path:
            self.configData = configLoader(config_path)
        else:
            self.configData = configLoader()
        self.monitors = sorted(get_monitors(), key=lambda m: m.x)
        self.pending_windows = []  # 待处理的 windowManager 实例

    def get_available_gestures(self):
        return [k for k in self.configData.data.keys() if k != '0']

    def launch_by_gesture(self, gesture, debug=False):
        """
        非阻塞启动：根据手势名启动应用，立即返回。
        窗口就绪后由 process_pending() 自动完成布局。
        """
        if gesture not in self.configData.data:
            raise ValueError(f"未在配置中找到手势：{gesture}")

        self.configData.set_template(gesture)
        app_list = self.configData.get_app_list()
        if not app_list:
            print(f"手势 {gesture} 下没有配置任何应用")
            return

        app_name = app_list[0]
        app_info = self.configData.get_app_info(app_name)

        wm = windowManager(
            app_info['name'],
            app_info['title_contains'],
            app_info['title_uncontains'],
            app_info['path'],
            app_info.get('arguments', []),
            run_as_admin=app_info.get('run_as_admin', False),
            wait_time=app_info.get('wait_time', 5000)
        )

        if debug:
            wm.get_window_info()

        layout = app_info.get('layout', 'full')
        monitor_idx = app_info.get('monitor', 0)
        if monitor_idx < len(self.monitors):
            monitor = self.monitors[monitor_idx]
        else:
            print(f"无效的显示器索引 {monitor_idx}，使用索引 0")
            monitor = self.monitors[0]

        wm.set_layout_info(layout, monitor)

        # 如果窗口已存在（hwnd 已设置），立即应用布局
        if wm.is_ready():
            wm.apply_layout()
        else:
            # 加入待处理列表，由 process_pending 轮询
            self.pending_windows.append(wm)

    def process_pending(self):
        """
        在主循环中调用，处理所有待就绪的窗口。
        对已找到的窗口执行布局，对超时的窗口丢弃。
        """
        if not self.pending_windows:
            return

        still_pending = []
        for wm in self.pending_windows:
            result = wm.try_acquire()
            if result is True:
                # 窗口就绪，执行布局
                wm.apply_layout()
            elif result is False:
                # 尚未就绪，继续等待
                still_pending.append(wm)
            # result is None → 超时，丢弃
        self.pending_windows = still_pending

    # 保留兼容旧模板的方法（可选）
    def RunTemplate(self, template_index=1, debug=False):
        self.configData.set_template(template_index)
        self.app_list = self.configData.get_app_list()
        if template_index == 0:
            self.hide_all()
            return
        self.hide_all()
        for app in self.app_list:
            app_info = self.configData.get_app_info(app)
            wm = windowManager(
                app_info['name'],
                app_info['title_contains'],
                app_info['title_uncontains'],
                app_info['path'],
                app_info.get('arguments', []),
                run_as_admin=app_info.get('run_as_admin', False),
                wait_time=app_info.get('wait_time', 5000)
            )
            # 旧版兼容：阻塞等待（使用 try_acquire 轮询）
            timeout = time.time() + app_info.get('wait_time', 5000) / 1000.0
            while not wm.is_ready() and time.time() < timeout:
                wm.try_acquire()
                time.sleep(0.05)
            if wm.is_ready():
                if debug:
                    wm.get_window_info()
                wm.apply_layout()
                wm.move_layout(app_info['layout'], self.monitors[app_info['monitor']])
                time.sleep(1)

    def hide_all(self):
        win32api.keybd_event(win32con.VK_LWIN, 0, 0, 0)
        win32api.keybd_event(ord('D'), 0, 0, 0)
        time.sleep(0.1)
        win32api.keybd_event(ord('D'), 0, win32con.KEYEVENTF_KEYUP, 0)
        win32api.keybd_event(win32con.VK_LWIN, 0, win32con.KEYEVENTF_KEYUP, 0)