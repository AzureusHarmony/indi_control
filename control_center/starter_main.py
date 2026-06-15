"""
测试用控制脚本 —— 位于「控制中心」目录
启动响指检测和手势识别子进程，并实时打印检测到的事件。
"""
import importlib.util
import os
import sys
import queue
import multiprocessing

controller_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(controller_dir)
snap_dir = os.path.join(project_root, "响指识别")
gesture_dir = os.path.join(project_root, "手势识别")

def load_module(module_name, file_path):
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_snap_worker(event_queue):
    snap_module = load_module("snap_worker_module", os.path.join(snap_dir, "main.py"))
    snap_module.run_detection(event_queue)


def run_gesture_worker(event_queue):
    gesture_module = load_module("gesture_worker_module", os.path.join(gesture_dir, "main.py"))
    gesture_module.run_detection(event_queue)


def parse_event(event):
    if not isinstance(event, str):
        return None, None
    if not event.startswith("[") or "]:" not in event:
        return None, None
    source, payload = event[1:].split("]:", 1)
    return source, payload


def main():
    event_queue = multiprocessing.Queue()

    processes = [
        multiprocessing.Process(
            target=run_snap_worker,
            args=(event_queue,),
            name="SnapDetector"
        ),
        multiprocessing.Process(
            target=run_gesture_worker,
            args=(event_queue,),
            name="GestureDetector"
        ),
    ]

    for process in processes:
        process.start()

    active_sources = {"snap", "gesture"}
    exited_sources = set()

    print("控制台已启动，监听响指和手势事件中...")
    print("按 Ctrl+C 终止程序\n")

    try:
        while True:
            try:
                event = event_queue.get(timeout=0.5)
            except queue.Empty:
                if all(not process.is_alive() for process in processes):
                    break
                continue

            source, payload = parse_event(event)
            if source is None:
                print(f"[Controller] 其他事件：{event}")
                continue

            if payload == "__exit__":
                exited_sources.add(source)
                print(f"[Controller] {source} 进程已退出")
                if exited_sources >= active_sources:
                    break
                continue

            if source == "snap":
                if payload == "detected":
                    print("[Controller] 响指事件：检测到响指！")
                else:
                    print(f"[Controller] 响指事件：未知类型 {payload}")
            elif source == "gesture":
                print(f"[Controller] 手势事件：{payload}")
            else:
                print(f"[Controller] 未知来源事件：{event}")

    except KeyboardInterrupt:
        print("\n[Controller] 收到中断信号，正在终止子进程...")
        for process in processes:
            process.terminate()
        for process in processes:
            process.join()
        sys.exit(0)

    for process in processes:
        process.join()
    print("[Controller] 程序结束")


if __name__ == "__main__":
    main()