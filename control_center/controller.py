"""
controller.py —— 响指唤醒 + 手势识别控制程序（单进程，无额外线程通讯）
依赖：pyaudio, opencv-python, mediapipe, torch
直接在 prototype-1 目录下运行，或显式添加路径后运行。
建议：在 prototype-1 目录下执行：
    python control_center/controller.py
"""
import sys
import os
import time
from collections import Counter
import traceback

import cv2
import mediapipe as mp
import pyaudio
import numpy as np

from window_launcher import windowLauncher

# ---------- 路径设置：将项目根目录 prototype-1 加入 sys.path ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))     # control_center/
PROJ_ROOT = os.path.dirname(BASE_DIR)                     # prototype-1/
if PROJ_ROOT not in sys.path:
    sys.path.insert(0, PROJ_ROOT)

# ---------- 导入响指检测包 ----------
from snap_detection.record import calculate_peak, Save_File
from snap_detection.snap import Load, is_Snap

# ---------- 导入手势识别函数 ----------
from hand_gesture_detection.hand_gesture import detect_gesture as detect_hand_gesture

# ---------- 常量 ----------
RATE = 16000
CHUNK_DURATION = 0.1          # 每次读取 0.1 秒音频
FRAME_DURATION = 0.5          # 响指检测帧长 0.5 秒
CHUNK_SIZE = int(RATE * CHUNK_DURATION)
FRAME_SIZE = int(RATE * FRAME_DURATION)
FORMAT = pyaudio.paInt16
CHANNELS = 1

AWAKE_TIMEOUT = 4.0           # 唤醒超时
GESTURE_BUFFER_SIZE = 10
GESTURE_STABLE_RATIO = 0.8

VALID_GESTURES = {
    "scissors": "剪刀手",
    "hook": "对号",
    "ok": "OK",
    "light": "上指",
    "thumbs_up": "点赞"
}

# ---------- 音频录制器 ----------
class AudioRecorder:
    def __init__(self, rate=RATE, chunk_size=CHUNK_SIZE, format=FORMAT, channels=CHANNELS):
        self.p = pyaudio.PyAudio()
        self.stream = self.p.open(
            format=format,
            channels=channels,
            rate=rate,
            input=True,
            frames_per_buffer=chunk_size
        )
        self.chunk_size = chunk_size

    def read_chunk(self):
        try:
            data = self.stream.read(self.chunk_size, exception_on_overflow=False)
            return data
        except Exception as e:
            print(f"音频读取异常: {e}")
            return b''

    def close(self):
        self.stream.stop_stream()
        self.stream.close()
        self.p.terminate()

# ---------- 响指检测器 ----------
class SnapDetector:
    def __init__(self):
        # 确定模型路径（基于 snap_detection 包所在目录）
        import snap_detection
        snap_dir = os.path.dirname(snap_detection.__file__)
        model_path = os.path.join(snap_dir, 'pth1', 'best_pth')
        device = 'cuda' if (__import__('torch').cuda.is_available()) else 'cpu'
        Load(model_path, device=device)

        # 滑动窗口相关
        self.buffer = b''
        self.prev_frame = None
        self.skip_next = False
        sample_width = pyaudio.get_sample_size(FORMAT)
        self.frame_bytes = FRAME_SIZE * sample_width

        # 临时 wav 文件（存放在 snap_detection/tmp/ 下）
        self.tmp_wav = os.path.join(snap_dir, 'tmp', 'tmp.wav')
        os.makedirs(os.path.dirname(self.tmp_wav), exist_ok=True)

    def feed_audio(self, chunk: bytes):
        self.buffer += chunk
        detected = False
        while len(self.buffer) >= self.frame_bytes:
            this_frame = self.buffer[:self.frame_bytes]
            self.buffer = self.buffer[self.frame_bytes:]

            if self.skip_next:
                self.skip_next = False
                self.prev_frame = None
                continue

            if self.prev_frame is not None:
                combined = self.prev_frame + this_frame
                peak = calculate_peak(combined)
                Save_File(self.tmp_wav, combined)

                similarity = 0.0
                if peak >= 2500:
                    similarity = is_Snap(self.tmp_wav)
                    print(f"[SnapDetector] peak={peak:.1f}, similarity={similarity:.3f}")

                if similarity > 0.85:
                    detected = True
                    self.prev_frame = None
                    self.skip_next = True
                else:
                    self.prev_frame = this_frame
            else:
                self.prev_frame = this_frame
        return detected

# ---------- 手势识别器 ----------
class GestureRecognizer:
    def __init__(self):
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            min_detection_confidence=0.7,
            min_tracking_confidence=0.5
        )
        self.mp_draw = mp.solutions.drawing_utils
        self.gesture_buffer = ['none'] * GESTURE_BUFFER_SIZE
        self.current_gesture = 'none'
        # 自定义绘制样式（可选：调颜色、粗细）
        self.landmark_style = self.mp_draw.DrawingSpec(
            color=(0, 255, 0), thickness=2, circle_radius=3)
        self.connection_style = self.mp_draw.DrawingSpec(
            color=(0, 255, 0), thickness=2)
    def process_frame(self, frame):
        """
        输入 BGR 摄像头帧，返回当前稳定手势字符串。
        显示纯黑背景 + 手部骨架（无摄像头画面）。
        """
        img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.hands.process(img_rgb)
        # 创建纯黑背景
        h, w, _ = frame.shape
        black_canvas = np.zeros((h, w, 3), dtype=np.uint8)
        gesture = 'none'
        if results.multi_hand_landmarks:
            hand_landmarks = results.multi_hand_landmarks[0]
            # 在黑色画布上绘制关键点与连线
            self.mp_draw.draw_landmarks(
                black_canvas,
                hand_landmarks,
                self.mp_hands.HAND_CONNECTIONS,
                self.landmark_style,
                self.connection_style
            )
            # 手势识别仍基于原图坐标
            landmarks = [(int(lm.x * w), int(lm.y * h)) for lm in hand_landmarks.landmark]
            gesture = detect_hand_gesture(landmarks, h, w)
        # 防抖逻辑
        self.gesture_buffer.pop(0)
        self.gesture_buffer.append(gesture)
        cnt = Counter(self.gesture_buffer)
        most_common = cnt.most_common(1)[0]
        if most_common[1] >= GESTURE_BUFFER_SIZE * GESTURE_STABLE_RATIO:
            self.current_gesture = most_common[0]
        # 在黑色画布上显示手势文字
        cv2.putText(black_canvas, f"Gesture: {self.current_gesture}", (10, 50),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        # 返回黑色画布用于显示
        return self.current_gesture, black_canvas
    
    def reset_buffer(self):
        self.gesture_buffer = ['none'] * GESTURE_BUFFER_SIZE
        self.current_gesture = 'none'

    def release(self):
        self.hands.close()

# ---------- 主控制器 ----------
class Controller:
    def __init__(self):
        self.audio = AudioRecorder()
        self.snap_detector = SnapDetector()
        self.gesture_recognizer = GestureRecognizer()
        self.window_launcher = windowLauncher()

        self.state = "SLEEP"
        self.awake_start_time = 0.0
        self.cap = None
        self.running = True

        print("[Controller] 初始化完成，进入休眠态，响指监听中...")

    def enter_awake(self):
        self.state = "AWAKE"
        self.awake_start_time = time.time()
        if self.cap is None or not self.cap.isOpened():
            self.cap = cv2.VideoCapture(0)
            if not self.cap.isOpened():
                print("[Controller] 无法打开摄像头，退回休眠态")
                self.state = "SLEEP"
                return
        print("[Controller] 已唤醒，摄像头开启，4秒内识别手势或响指退出")

    def leave_awake(self):
        self.state = "SLEEP"
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        cv2.destroyAllWindows()
        print("[Controller] 已退出唤醒态，返回休眠")

    def execute_gesture_action(self, gesture):
        action_desc = VALID_GESTURES.get(gesture, "未知动作")
        print(f"[Gesture Action] 执行手势: {gesture} ({action_desc})")
        try:
            self.window_launcher.launch_by_gesture(gesture)
        except Exception as e:
            print(f"启动窗口失败: {e}")

    def run(self):
        last_gesture = 'none'
        while self.running:
            try:
                # ★ 处理待就绪的窗口（非阻塞轮询）
                self.window_launcher.process_pending()

                # 1. 读取音频块
                audio_chunk = self.audio.read_chunk()
                # 2. 响指检测
                snap = self.snap_detector.feed_audio(audio_chunk)

                if snap:
                    if self.state == "SLEEP":
                        self.enter_awake()
                    elif self.state == "AWAKE":
                        self.leave_awake()

                if self.state == "AWAKE":
                    if time.time() - self.awake_start_time > AWAKE_TIMEOUT:
                        print("[Controller] 唤醒超时，退出")
                        self.leave_awake()
                        continue

                    if self.cap is None or not self.cap.isOpened():
                        print("[Controller] 摄像头未就绪")
                        self.leave_awake()
                        continue

                    ret, frame = self.cap.read()
                    if not ret:
                        print("[Controller] 摄像头读取失败，退出唤醒")
                        self.leave_awake()
                        continue

                    # 手势识别（返回手势名和显示帧）
                    gesture, display_frame = self.gesture_recognizer.process_frame(frame)
                    cv2.imshow("Hand Gesture", display_frame)
                    cv2.namedWindow("Hand Gesture", cv2.WINDOW_NORMAL)
                    cv2.resizeWindow("Hand Gesture", 640, 480)
                    cv2.moveWindow("Hand Gesture", 0, 0)   # 放在屏幕左上角区域
                    cv2.imshow("Hand Gesture", display_frame)

                    if (gesture != 'none' and
                            gesture in VALID_GESTURES and
                            last_gesture != gesture):
                        self.execute_gesture_action(gesture)
                        self.leave_awake()
                        self.gesture_recognizer.reset_buffer()
                        last_gesture = 'none'
                    else:
                        last_gesture = gesture

                    key = cv2.waitKey(1) & 0xFF
                    if key == ord('q'):
                        self.running = False
                        break

                else:  # SLEEP
                    if self.cap is not None:
                        self.cap.release()
                        self.cap = None
                        cv2.destroyAllWindows()

            except KeyboardInterrupt:
                self.running = False
            except Exception as e:
                print(f"[Controller] 主循环异常: {e}")
                traceback.print_exc()
                self.running = False

        # 清理
        print("[Controller] 正在退出...")
        self.audio.close()
        self.gesture_recognizer.release()
        if self.cap is not None:
            self.cap.release()
        cv2.destroyAllWindows()
        print("[Controller] 清理完成，程序结束")

if __name__ == "__main__":
    ctrl = Controller()
    ctrl.run()