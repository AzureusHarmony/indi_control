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
    def __init__(self, filepath=os.path.join(BASE_DIR, 'config.json')):
        self.filepath = filepath
        with open(self.filepath, 'r', encoding='utf-8') as file:
            self.data = json.load(file)

    def set_template(self, index):
        self.templateIndex = index

    def get_template_list(self):
        return self.data.keys()

    def get_app_list(self):
        return list(self.data[f'template{self.templateIndex}'].keys())

    def get_app_info(self, app_name):
        return self.data[f'template{self.templateIndex}'][app_name]
        
class windowManager:
    def __init__(self, name, title_contains, title_uncontains, path, arguments=[], run_as_admin=False, wait_time=5000):
        print("===============================")
        print(f"初始化窗口管理器，目标窗口名称：{name}")
        self.name = name
        self.hwnd = None

        windows = self.init_find_windows(title_contains, title_uncontains)
        if windows:
            self.hwnd = windows[0]
            print(f"已找到目标窗口，句柄：{self.hwnd}")
        else:
            print("未找到目标窗口，尝试启动应用程序...")
            self.launch_application(path, arguments, admin=run_as_admin)
            for i in range(wait_time): # 尝试wait_time毫秒
                windows = self.init_find_windows(title_contains, title_uncontains)
                if windows:
                    self.hwnd = windows[0]
                    print(f"应用程序启动成功，已找到目标窗口，句柄：{self.hwnd}")
                    break
                time.sleep(0.001)

            if not self.hwnd:
                print("启动应用程序后仍未找到目标窗口。")
            
                
    def init_find_windows(self, title_contains, title_uncontains):
        windows = []
        def callback(hwnd, extra):
            if not win32gui.IsWindowVisible(hwnd):
                return
            window_title = win32gui.GetWindowText(hwnd).lower()
            for keyword in title_contains:
                if keyword.lower() not in window_title:
                    return
            for keyword in title_uncontains:
                if keyword.lower() in window_title:
                    return
            windows.append(hwnd)
            return True
        win32gui.EnumWindows(callback, None)
        return windows

    def get_window_info(self):
        if not self.hwnd:
            print("无效的窗口句柄。")
            return
        
        title = win32gui.GetWindowText(self.hwnd)
        class_name = win32gui.GetClassName(self.hwnd)
        left, top, right, bottom = win32gui.GetWindowRect(self.hwnd)
        width = right - left
        height = bottom - top

        placement = win32gui.GetWindowPlacement(self.hwnd)
        print(f"窗口标题: {title}")
        print(f"窗口类名: {class_name}")
        print(f"窗口位置: ({left}, {top})")
        print(f"窗口大小: ({width}x{height})")
        print(f"窗口状态信息: {placement}")

        return {
            "title": title,
            "class_name": class_name,
            "position": (left, top),
            "size": (width, height),
            "placement": placement
        }

    def control_window(self, action, debug=False):
        if not self.hwnd:
            print("无效的窗口句柄，无法控制窗口。")
            return False

        if action == 'show':
            win32gui.ShowWindow(self.hwnd, win32con.SW_SHOW)
            print("窗口已显示。")

        if action == 'hide':
            win32gui.ShowWindow(self.hwnd, win32con.SW_HIDE)
            print("窗口已隐藏。")

        if action == 'maximize':
            win32gui.ShowWindow(self.hwnd, win32con.SW_MAXIMIZE)
            print("窗口已最大化。")

        if action == 'minimize':
            win32gui.ShowWindow(self.hwnd, win32con.SW_MINIMIZE)
            print("窗口已最小化。")

        if action == 'upper':
            try:
                # 获取前台窗口所属线程
                foreground_thread = ctypes.windll.user32.GetWindowThreadProcessId(
                    ctypes.windll.user32.GetForegroundWindow(), None)
                # 获取目标窗口所属线程
                target_thread = ctypes.windll.user32.GetWindowThreadProcessId(self.hwnd, None)
                
                # 附加线程输入
                if foreground_thread != target_thread:
                    ctypes.windll.user32.AttachThreadInput(foreground_thread, target_thread, True)
                
                # 恢复并置顶
                win32gui.ShowWindow(self.hwnd, win32con.SW_RESTORE)
                win32gui.SetWindowPos(self.hwnd, win32con.HWND_TOPMOST, 0, 0, 0, 0,
                                    win32con.SWP_NOMOVE | win32con.SWP_NOSIZE)
                win32gui.SetForegroundWindow(self.hwnd)
                # 取消总在最前
                win32gui.SetWindowPos(self.hwnd, win32con.HWND_NOTOPMOST, 0, 0, 0, 0,
                                    win32con.SWP_NOMOVE | win32con.SWP_NOSIZE)
                
                # 分离线程输入
                if foreground_thread != target_thread:
                    ctypes.windll.user32.AttachThreadInput(foreground_thread, target_thread, False)
                
                print("窗口已置于最前。")
            except Exception as e:
                print(f"置顶失败: {e}")
                return False

        if action == 'restore':
            win32gui.ShowWindow(self.hwnd, win32con.SW_RESTORE)
            print("窗口已还原。")

        return True
    
    def move_window(self, x, y, width=1280, height=720):
        if not self.hwnd:
            print("无效的窗口句柄，无法移动窗口。")
            return False

        win32gui.MoveWindow(self.hwnd, x, y, width, height, True)
        print(f"窗口已移动到 ({x}, {y}) 并调整大小为 ({width}x{height})。")
        return True
    
    def launch_application(self, path, arguments=[], admin=False):
        cmd = [path] + arguments
        try:
            if admin:
                # 方法1：使用 PowerShell Start-Process（推荐）
                cmd_str = ' '.join([f'"{arg}"' if ' ' in arg else arg for arg in [path] + arguments])
                powershell_cmd = f'Start-Process "{path}" -ArgumentList \'{cmd_str[len(path)+1:]}\' -Verb RunAs'
                
                process = subprocess.Popen(
                    ['powershell', '-Command', powershell_cmd],
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
            else:
                subprocess.Popen(cmd)
                print(f"应用程序已启动: {cmd}")
                return True
        except Exception as e:
            print(f"启动应用程序失败: {e}")
            return False
        
    def move_layout(self, layout, monitor):
        if layout == 'full':
            self.move_window(monitor.x, monitor.y)
            self.control_window('maximize')
        if layout == 'upper_half':
            self.move_window(monitor.x, monitor.y, monitor.width, monitor.height // 2)
            self.control_window('show')
            self.control_window('upper')
        if layout == 'lower_half':
            self.move_window(monitor.x, monitor.y + monitor.height // 2, monitor.width, monitor.height // 2)
            self.control_window('show')
            self.control_window('upper')
        if layout == 'left_half':
            self.move_window(monitor.x, monitor.y, monitor.width // 2, monitor.height)
            self.control_window('show')
            self.control_window('upper')
        if layout == 'right_half':
            self.move_window(monitor.x + monitor.width // 2, monitor.y, monitor.width // 2, monitor.height)
            self.control_window('show')
            self.control_window('upper')


class windowLauncher:
    def __init__(self):
        self.configData = configLoader()
        self.monitors = sorted(get_monitors(), key=lambda m: m.x)

    def RunTemplate(self, template_index=1, debug=False):
        self.configData.set_template(template_index)
        self.app_list = self.configData.get_app_list()

        if template_index == 0:
            self.hide_all()
            return

        self.hide_all()
        for app in self.app_list:
            app_info = self.configData.get_app_info(app)

            wm = windowManager(app_info['name'], 
                               app_info['title_contains'],
                               app_info['title_uncontains'],
                               app_info['path'], 
                               app_info['arguments'],
                               run_as_admin=app_info['run_as_admin'], 
                               wait_time=app_info['wait_time'])
            if debug:
                wm.get_window_info()
            wm.control_window('show')
            wm.control_window('upper')
            wm.control_window('restore')
            for i in range(1):
                wm.move_layout(app_info['layout'], self.monitors[app_info['monitor']])
                time.sleep(1)

    def hide_all(self):
        win32api.keybd_event(win32con.VK_LWIN, 0, 0, 0)
        win32api.keybd_event(ord('D'), 0, 0, 0)
        time.sleep(0.1)
        win32api.keybd_event(ord('D'), 0, win32con.KEYEVENTF_KEYUP, 0)
        win32api.keybd_event(win32con.VK_LWIN, 0, win32con.KEYEVENTF_KEYUP, 0)

    def get_template_len(self):
        print(f"当前模板数量: {len(self.configData.get_template_list()) - 1}")
        return len(self.configData.get_template_list()) - 1 # 减去隐藏模板



def debug():
    print("Debugging window_launcher.py")

    Launcher = windowLauncher()
    Launcher.RunTemplate(template_index=2, debug=True)


def debug2():
    monitors_sorted = sorted(get_monitors(), key=lambda m: m.x)
    wm = windowManager("notepad", ['untitled'], [], "C:\\Windows\\System32\\notepad.exe")
    wm.control_window('show')
    wm.control_window('upper')
    wm.move_window(monitors_sorted[0].x, monitors_sorted[0].y, monitors_sorted[0].width, monitors_sorted[0].height)

    

if __name__ == '__main__':
    debug()

    
        