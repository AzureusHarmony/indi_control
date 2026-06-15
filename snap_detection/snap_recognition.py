"""
响指检测主程序（可独立运行，也可作为子进程模块被调用）
当作为子进程运行时，通过 multiprocessing.Queue 把事件发送给父进程。
事件字符串：'1'（单响指）、'2'（双响指）、'3'（三响指及以上）
"""
import os
import sys
import time
import multiprocessing
from datetime import datetime
try:
    import torch
except Exception:
    torch = None

# ---------- 基础路径设置 ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# from window_launcher import windowLauncher
from record import Save_File, Record_buffer, calculate_peak
from snap import is_Snap, Load
# from draw import PRTS

TMP_DIR = os.path.join(BASE_DIR, "tmp")
os.makedirs(TMP_DIR, exist_ok=True)
TMP_WAV = os.path.join(TMP_DIR, "tmp.wav")

# ---------- 模型加载函数 ----------
def load_model():
    """加载预训练模型（必须在子进程中调用，因为模型中含全局变量）"""
    model_path = os.path.join(BASE_DIR, 'pth1', 'best_pth')  # 请根据实际路径修改
    # 如果系统没有可用的 CUDA（或 torch 本身不可用），回退到 CPU
    device = 'cuda' if (torch is not None and getattr(torch, 'cuda', None) is not None and torch.cuda.is_available()) else 'cpu'
    Load(model_path, device=device)


# ---------- 原辅助类（可保留，不影响事件发送） ----------
class Azureus:
    def __init__(self, template_len):
        self.status = 0
        self.template_len = template_len

    def roll(self, lower_bound, upper_bound):
        if lower_bound <= 0 or upper_bound > self.template_len or lower_bound > upper_bound:
            print("Invalid bounds for rolling status.")
            return
        if self.status < lower_bound or self.status > upper_bound:
            self.status = lower_bound - 1
        self.status += 1
        if self.status > upper_bound:
            self.status = lower_bound

    def roll_all(self):
        self.roll(1, self.template_len)

    def set_status(self, status):
        if status <= self.template_len:
            self.status = status
        else:
            self.status = 0
            print("Status out of range, reset to 0")

    def decide(self, day_status="day", coincidence="regular"):
        if coincidence == "regular":
            self.roll(1, 3)
        elif coincidence == "time_depend":
            time_manager = TimeManager()
            time = time_manager.get_day_night()
            if time == 'day':
                self.roll(4, 4)
            elif time == 'night':
                self.roll(5, 5)
        else:
            print("没有匹配到合适的情况，状态不变")
        return self.status


class TimeManager:
    def __init__(self):
        self.time_dict = {"year": 0, "month": 0, "day": 0, "hour": 0, "minute": 0, "second": 0}
        self.update_time()

    def update_time(self):
        now = datetime.now()
        self.time_dict["year"] = now.year
        self.time_dict["month"] = now.month
        self.time_dict["day"] = now.day
        self.time_dict["hour"] = now.hour
        self.time_dict["minute"] = now.minute
        self.time_dict["second"] = now.second

    def get_day_night(self):
        self.update_time()
        hour = self.time_dict["hour"]
        return "day" if 6 < hour < 23 else "night"


# ---------- 核心检测循环（事件通过 queue 发送） ----------
def run_detection(queue: multiprocessing.Queue = None):
    """滑动窗口 + 检测后跳过方案"""
    load_model()

    # ========== 旧方案状态变量 ==========
    prev_frame = None   # 前一帧 0.5s 音频 (bytes)
    skip_next  = False  # 是否跳过下一帧

    print("[Detector] 开始监听响指（滑动窗口 + 触发后跳过模式）...")
    try:
        while True:
            # ---------- 步骤1：如果上一轮要求跳过，这次直接睡 0.5 秒 ----------
            if skip_next:
                time.sleep(0.5)          # 下一帧不参与识别，白等 0.5s
                skip_next = False
                # 注意：prev_frame 在触发时已被清为 None，所以继续循环时窗口从零开始
                continue

            # ---------- 步骤2：录制当前 0.5s 帧 ----------
            this_frame = Record_buffer()  # 假设返回 0.5 秒 PCM 字节流

            # ---------- 步骤3：拼接滑动窗口 ----------
            if prev_frame is not None:
                combined = prev_frame + this_frame   # 1 秒窗口
            else:
                print("等待下一帧以形成完整窗口...")
                prev_frame = this_frame  # 先保存当前帧，等待下一帧形成完整窗口
                continue # 当前没有前一帧，无法形成完整窗口，继续等待下一帧

            peak = calculate_peak(combined)
            Save_File(TMP_WAV, combined)

            # ---------- 步骤4：是否需要省算力 -----
            if peak < 2500:
                similarity = 0.0
            else:
                similarity = is_Snap(TMP_WAV)
                print(f"debug: 当前帧峰值={peak:.1f}")

            # ---------- 步骤5：响指处理 ----------
            if similarity > 0.85:
                print(f"[Detector] 检测到响指，相似度={similarity:.3f}")

                # 发送事件（单响指）
                if queue is not None:
                    queue.put("[snap]:detected")

                # 清除“当前帧”和“前一帧”信息
                prev_frame = None
                # this_frame 直接丢弃（不再赋值给 prev_frame）

                # 设置跳过下一帧的 flag
                skip_next = True
                # 本轮结束，不更新 prev_frame，直接进入下一次循环
            else:
                # ---------- 未触发，正常推进窗口 ----------
                prev_frame = this_frame

            # 控制循环频率（可留空，因为录制本身会阻塞）
            # time.sleep(0.01)  # 可根据实际 CPU 情况打开或关闭

    except KeyboardInterrupt:
        print("[Detector] 检测进程被用户中断")
    finally:
        if queue is not None:
            queue.put("[snap]:__exit__")
        print("[Detector] 检测循环退出")

# ---------- 主入口：允许独立运行或作为模块导入 ----------
if __name__ == "__main__":
    # 独立运行时，不依赖外部 queue，仅本地工作（适合调试）
    run_detection(queue=None)