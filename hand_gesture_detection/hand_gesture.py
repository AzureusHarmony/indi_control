from collections import Counter

import cv2
import mediapipe as mp

def detect_gesture(landmarks, h, w):
    """
    landmarks: 列表，每隔元素是一个元组 (x, y)，表示手部关键点的像素坐标
    返回手势名称字符串
    """
    if not landmarks or len(landmarks) < 21:
        return "None"
    # 提取常用点
    tip_ids = [4, 8, 12, 16, 20] # 大拇指尖、食指尖、中指尖、无名指尖、小指尖
    pip_ids = [3, 6, 10, 14, 18] # 大拇指根、食指PIP、中指PIP、无名指PIP、小指PIP
    # 判断手指是否伸直: 指尖y < pip y（指尖在上）
    finger_straight = []
    for tip, pip in zip(tip_ids, pip_ids):
        if tip == 4: # 大拇指的特殊处理
            continue
        if landmarks[tip][1] < landmarks[pip][1]:
            finger_straight.append(True)
        else:
            finger_straight.append(False)

    # 大拇指判断：
    # 拇指尖4和食指根部5的距离
    # 拇指尖4和中指第二关节11距离
    # 拇指尖4和无名指第二关节15距离
    # 的最小值大于某个阈值（比如30像素）则认为伸直
    thumb_tip = landmarks[4]
    index_base = landmarks[5]
    thumb_distance = ((thumb_tip[0] - index_base[0]) ** 2 + (thumb_tip[1] - index_base[1]) ** 2) ** 0.5
    middle_joint = landmarks[11]
    thumb_to_middle_distance = ((thumb_tip[0] - middle_joint[0]) ** 2 + (thumb_tip[1] - middle_joint[1]) ** 2) ** 0.5
    ring_joint = landmarks[15]
    thumb_to_ring_distance = ((thumb_tip[0] - ring_joint[0]) ** 2 + (thumb_tip[1] - ring_joint[1]) ** 2) ** 0.5
    thumb_straight = thumb_distance > 30 and thumb_to_middle_distance > 30 and thumb_to_ring_distance > 30 # 阈值可以调整!
    # 其他四根手指的伸直状态
    index_straight = finger_straight[0]
    middle_straight = finger_straight[1]
    ring_straight = finger_straight[2]
    pinky_straight = finger_straight[3]
    # ----手势判断----
    # 剪刀手：食指和中指伸直，其他手指弯曲
    if index_straight and middle_straight and not ring_straight and not pinky_straight and not thumb_straight:
        return "scissors"
    # 对号手势：大拇指和食指伸直，其他手指弯曲
    if thumb_straight and index_straight and not middle_straight and not ring_straight and not pinky_straight:
        return "hook"
    # ok手势：拇指和食指靠近，其他三手指伸直
    thumb_index_distance = ((landmarks[4][0] - landmarks[8][0]) ** 2 + (landmarks[4][1] - landmarks[8][1]) ** 2) ** 0.5
    if thumb_index_distance < 30 and middle_straight and ring_straight and pinky_straight:
        return "ok"
    # 点赞手势：大拇指伸直，其他四指弯曲
    if thumb_straight and not index_straight and not middle_straight and not ring_straight and not pinky_straight:
        return "thumbs_up"
    # 上指手势：食指伸直，其他四指弯曲
    if index_straight and not thumb_straight and not middle_straight and not ring_straight and not pinky_straight:
        return "light"
    return "none"

def run_detection(queue=None):
    mp_hands = mp.solutions.hands
    hands = mp_hands.Hands(
        static_image_mode = False,
        max_num_hands = 1,
        min_detection_confidence = 0.7,
        min_tracking_confidence = 0.5)

    mp_draw = mp.solutions.drawing_utils

    # 防抖参数
    GESTURE_BUFFER_SIZE = 10
    gesture_buffer = ['none'] * GESTURE_BUFFER_SIZE
    current_gesture = 'none'

    # 打开摄像头
    cap = cv2.VideoCapture(0)

    if not cap.isOpened():
        print("Cannot open camera")
        exit()

    while True:
        success, frame = cap.read()
        if not success:
            print("无法读取帧")
            break

        # BGR转RGB
        img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = hands.process(img_rgb)

        # 如果检测到手
        if results.multi_hand_landmarks:
            hand_landmarks = results.multi_hand_landmarks[0] # 取第一只手
            # 绘制手部关键点/连接
            mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)
            # 获取全部点的像素坐标
            h, w, _ = frame.shape
            landmarks = [(int(lm.x * w), int(lm.y * h)) for lm in hand_landmarks.landmark]
            # 手势识别
            gesture = detect_gesture(landmarks, h, w)
        else:
            gesture = 'none'

        # 更新历史缓冲区
        gesture_buffer.pop(0)
        gesture_buffer.append(gesture)
        # 检查缓冲区是否多数相同
        cnt = Counter(gesture_buffer)
        most_common = cnt.most_common(1)[0]
        if most_common[1] >= GESTURE_BUFFER_SIZE * 0.8: # 80%一致
            if most_common[0] != current_gesture:
                current_gesture = most_common[0]
                if current_gesture != 'none':
                    print(f"Detected gesture: {current_gesture}")
                    if queue is not None:
                        queue.put(f"[gesture]:{current_gesture}")

        # 画面上显示当前稳定的手势
        cv2.putText(frame, f"Gesture: {current_gesture}", (10, 50),\
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        # 显示画面
        cv2.imshow("Hand Gesture", frame)
        # q键退出
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()

    if queue is not None:
        queue.put("[gesture]:__exit__")


def main(queue=None):
    run_detection(queue)

if __name__ == "__main__":
    main()