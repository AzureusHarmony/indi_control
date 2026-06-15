import tkinter as tk
from PIL import Image, ImageTk
import threading
import time
import screeninfo
import queue
import atexit
import random


class PRTS:
    def __init__(self, index=0):
        self._index = index
        self._command_queue = queue.Queue()
        self._root = None
        self._drawers = []  # 存储当前显示的窗口
        self._running = True
        self._shake_job = None  # 存储抖动任务ID
        self.stasisFlag = False
        
        # 启动后台线程处理GUI
        self._gui_thread = threading.Thread(target=self._gui_thread_func, daemon=True)
        self._gui_thread.start()
        
        # 确保程序退出时清理资源
        atexit.register(self._cleanup)

    def _gui_thread_func(self):
        """后台线程:运行Tkinter主循环"""
        self._root = tk.Tk()
        self._root.withdraw()  # 隐藏根窗口
        
        # 定期检查命令队列
        def check_commands():
            try:
                while True:
                    cmd = self._command_queue.get_nowait()
                    if cmd["type"] == "display":
                        self._create_drawers(cmd["duration"])
                    elif cmd["type"] == "stop":
                        self._destroy_drawers()
            except queue.Empty:
                pass
            self._root.after(50, check_commands)
        
        self._root.after(50, check_commands)
        self._root.mainloop()

    def _shake_windows(self):
        """让所有窗口产生抖动效果"""
        if self.stasisFlag:
            return


        if not self._drawers:
            return
            
        try:
            for drawer, photo, base_x, base_y in self._drawers:
                drawer.lift()
                drawer.attributes('-topmost', True)

                # 生成随机偏移量（-10到10像素）
                offset_x = random.randint(-self.offset, self.offset)
                offset_y = random.randint(-self.offset, self.offset)
                
                # 更新窗口位置
                new_x = base_x + offset_x
                new_y = base_y + offset_y
                drawer.geometry(f'400x400+{new_x}+{new_y}')
            
            # 继续下一次抖动（每50-100毫秒抖动一次）
            shake_interval = random.randint(25, 150)
            self._shake_job = self._root.after(shake_interval, self._shake_windows)
            self.offset = min(self.offset + 2, 100)  # 最大偏移量
            if self.offset > 30:
                self.offset += 5
            # print(f"debug: current offset: {self.offset}")
            
        except Exception as e:
            print(f"抖动时出错: {e}")

    def _create_drawers(self, duration):
        """在所有显示器上创建图片窗口"""
        self._destroy_drawers()  # 先清除现有窗口

        screens = screeninfo.get_monitors()
        self._drawers = []
        self.offset = 1
        
        try:
            for screen in screens:
                # 计算屏幕中心位置
                center_x = screen.x + (screen.width - 400) // 2
                center_y = screen.y + (screen.height - 400) // 2
                
                # 创建图片窗口
                drawer = tk.Toplevel(self._root)
                drawer.overrideredirect(True)
                drawer.attributes('-topmost', True)
                
                # 加载图片
                image = Image.open(f"./pic/icon{self._index}.png").convert("RGBA")
                photo = ImageTk.PhotoImage(image)
                
                # 创建画布并显示图片
                canvas = tk.Canvas(drawer, width=400, height=400, bg='white', highlightthickness=0)
                canvas.pack()
                canvas.create_image(200, 200, anchor=tk.CENTER, image=photo)
                
                # 设置透明背景
                drawer.attributes('-transparentcolor', 'white')
                drawer.geometry(f'400x400+{center_x}+{center_y}')
                
                # 保存窗口和基础位置（用于抖动）
                self._drawers.append((drawer, photo, center_x, center_y))
            
            # 启动抖动效果
            self._shake_windows()
            
            # 设置自动销毁
            if duration > 0:
                self._root.after(int(duration * 1000), self._destroy_drawers)
                
        except Exception as e:
            print(f"创建窗口时出错: {e}")
            self._destroy_drawers()

    def _destroy_drawers(self):
        """销毁所有显示窗口"""
        # 停止抖动
        if self._shake_job:
            try:
                self._root.after_cancel(self._shake_job)
                self._shake_job = None
            except:
                pass
        
        # 销毁窗口
        for drawer, *_ in self._drawers:
            try:
                drawer.destroy()
            except:
                pass
        self._drawers = []

    def display(self, duration=5):
        """显示图片（线程安全）"""
        self._command_queue.put({
            "type": "display",
            "duration": duration
        })

    def stasis(self):
        self.stasisFlag = True

    def activate(self):
        self.stasisFlag = False

    def stop(self):
        """停止所有显示（线程安全）"""
        self._command_queue.put({
            "type": "stop"
        })
        self.stasisFlag = False

    def _cleanup(self):
        """清理资源"""
        self._running = False
        self.stop()
        
        # 关闭Tkinter
        if self._root:
            try:
                self._root.quit()
                self._root.destroy()
            except:
                pass
        
        # 等待线程结束
        if self._gui_thread.is_alive():
            self._gui_thread.join(timeout=1.0)


if __name__ == "__main__":
    PRTS_D = PRTS(index=2)
    for i in range(1, 6):
        print(f"Displaying {i}/5 times...")
        PRTS_D.display(duration=3)
        input("Press Enter to continue...")
        PRTS_D.stop()