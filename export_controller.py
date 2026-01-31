"""
export_controller.py - 数据导出控制器

功能：
    控制 export_single_timestep.py 的执行
    按顺序导出每个时间步，每次导出完成后验证数据完整性
    支持断点续传：自动跳过已完成的时间步

工作流程：
    1. 检查已完成的时间步
    2. 启动 export_single_timestep.py 导出下一个时间步
    3. 等待导出完成
    4. 验证数据完整性
    5. 如果成功，继续下一个时间步；如果失败，停止并报告错误

用法：
    python export_controller.py                    # 从配置的起始时间步开始
    python export_controller.py --start 5         # 从时间步 5 开始
    python export_controller.py --start 5 --end 10  # 导出时间步 5-10
    python export_controller.py --resume          # 自动检测并续传
"""

import os
import sys
import json
import time
import subprocess
import argparse
from datetime import datetime
from typing import List, Optional

from export_config import ExportConfig, print_config


def get_completed_timesteps(config: ExportConfig) -> List[int]:
    """
    获取已完成的时间步列表

    Args:
        config: 导出配置

    Returns:
        list: 已完成的时间步编号列表
    """
    completed = []

    if not os.path.exists(config.OUTPUT_DIR):
        return completed

    file_prefix = config.file_prefix  # 例如：sabl2048high_25x25x25_

    for filename in os.listdir(config.OUTPUT_DIR):
        if filename.startswith(file_prefix) and filename.endswith(config.FILE_EXTENSION):
            # 提取时间步编号
            try:
                timestep_str = filename[len(file_prefix):-len(config.FILE_EXTENSION)]
                timestep = int(timestep_str)

                # 验证文件完整性
                filepath = os.path.join(config.OUTPUT_DIR, filename)
                if verify_file_quick(filepath):
                    completed.append(timestep)
            except ValueError:
                continue

    return sorted(completed)


def verify_file_quick(filepath: str) -> bool:
    """
    快速验证文件是否有效

    Args:
        filepath: 文件路径

    Returns:
        bool: 文件是否有效
    """
    try:
        import h5py
        with h5py.File(filepath, 'r') as f:
            # 检查必要的数据集存在
            if 'velocity' not in f:
                return False
            if 'timestep' not in f:
                return False
            # 检查 velocity 数据不为空
            if f['velocity'].shape[0] == 0:
                return False
        return True
    except Exception:
        return False


def read_status(status_file: str) -> Optional[dict]:
    """读取状态文件"""
    if not os.path.exists(status_file):
        return None
    try:
        with open(status_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def wait_for_completion(config: ExportConfig, timeout: float = 3600) -> dict:
    """
    等待导出完成

    Args:
        config: 导出配置
        timeout: 超时时间（秒）

    Returns:
        dict: 最终状态
    """
    start_time = time.time()

    while True:
        status = read_status(config.status_file)

        if status is None:
            time.sleep(config.CHECK_INTERVAL)
            continue

        if status.get('status') in ['completed', 'failed']:
            return status

        # 检查超时
        if time.time() - start_time > timeout:
            return {'status': 'timeout', 'error': f'超时 ({timeout}s)'}

        time.sleep(config.CHECK_INTERVAL)


def run_export(config: ExportConfig, timestep: int) -> bool:
    """
    运行单时间步导出

    Args:
        config: 导出配置
        timestep: 时间步编号

    Returns:
        bool: 是否成功
    """
    print(f"\n{'='*60}")
    print(f"开始导出时间步: {timestep}")
    print(f"{'='*60}")

    # 构建命令
    script_path = os.path.join(os.path.dirname(__file__), 'export_single_timestep.py')
    cmd = [
        sys.executable,
        script_path,
        '--timestep', str(timestep),
        '--output-dir', config.OUTPUT_DIR
    ]

    print(f"执行命令: {' '.join(cmd)}")

    # 运行导出程序
    try:
        result = subprocess.run(
            cmd,
            cwd=os.path.dirname(__file__),
            capture_output=False,  # 直接输出到控制台
            text=True
        )

        if result.returncode != 0:
            print(f"[错误] 导出程序返回错误码: {result.returncode}")
            return False

    except Exception as e:
        print(f"[错误] 运行导出程序失败: {e}")
        return False

    # 读取最终状态
    status = read_status(config.status_file)
    if status and status.get('status') == 'completed' and status.get('valid'):
        return True

    return False


def run_export_async(config: ExportConfig, timestep: int) -> subprocess.Popen:
    """
    异步运行单时间步导出（用于服务器环境）

    Args:
        config: 导出配置
        timestep: 时间步编号

    Returns:
        Popen: 子进程对象
    """
    script_path = os.path.join(os.path.dirname(__file__), 'export_single_timestep.py')
    cmd = [
        sys.executable,
        script_path,
        '--timestep', str(timestep),
        '--output-dir', config.OUTPUT_DIR
    ]

    # 启动子进程
    process = subprocess.Popen(
        cmd,
        cwd=os.path.dirname(__file__),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True
    )

    return process


def main():
    parser = argparse.ArgumentParser(description='数据导出控制器')
    parser.add_argument('--start', type=int, help='起始时间步（覆盖配置）')
    parser.add_argument('--end', type=int, help='结束时间步（覆盖配置）')
    parser.add_argument('--resume', action='store_true', help='自动检测并续传')
    parser.add_argument('--async-mode', action='store_true', help='异步模式（适用于服务器）')
    parser.add_argument('--dry-run', action='store_true', help='仅显示计划，不执行')
    args = parser.parse_args()

    config = ExportConfig()

    # 确定时间范围
    t_start = args.start if args.start is not None else config.T_START
    t_end = args.end if args.end is not None else config.T_END

    print("=" * 60)
    print("数据导出控制器")
    print("=" * 60)
    print_config(config)

    # 获取已完成的时间步
    completed = get_completed_timesteps(config)
    print(f"\n已完成的时间步: {completed if completed else '无'}")

    # 确定待导出的时间步
    all_timesteps = list(range(t_start, t_end + 1))
    pending = [t for t in all_timesteps if t not in completed]

    print(f"待导出的时间步: {pending if pending else '无'}")

    if not pending:
        print("\n[完成] 所有时间步已导出")
        return

    if args.dry_run:
        print("\n[Dry Run] 以下时间步将被导出:")
        for t in pending:
            print(f"  - t={t} -> {config.get_output_filepath(t)}")
        return

    # 创建输出目录
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)

    # 开始导出
    print(f"\n开始导出 {len(pending)} 个时间步...")
    start_time = datetime.now()

    success_count = 0
    fail_count = 0

    for i, timestep in enumerate(pending):
        print(f"\n进度: {i+1}/{len(pending)}")

        if args.async_mode:
            # 异步模式：启动进程后等待完成
            process = run_export_async(config, timestep)

            # 实时输出
            for line in process.stdout:
                print(line, end='')

            process.wait()

            # 检查状态
            status = read_status(config.status_file)
            success = status and status.get('status') == 'completed' and status.get('valid')
        else:
            # 同步模式
            success = run_export(config, timestep)

        if success:
            success_count += 1
            print(f"[OK] 时间步 {timestep} 导出成功")
        else:
            fail_count += 1
            print(f"[失败] 时间步 {timestep} 导出失败")

            # 询问是否继续
            response = input("是否继续导出下一个时间步? (y/n): ").strip().lower()
            if response != 'y':
                print("用户中止导出")
                break

    # 总结
    end_time = datetime.now()
    duration = end_time - start_time

    print("\n" + "=" * 60)
    print("导出完成")
    print("=" * 60)
    print(f"成功: {success_count}")
    print(f"失败: {fail_count}")
    print(f"总耗时: {duration}")

    # 最终验证
    final_completed = get_completed_timesteps(config)
    print(f"\n最终已完成的时间步: {final_completed}")

    missing = [t for t in all_timesteps if t not in final_completed]
    if missing:
        print(f"缺失的时间步: {missing}")
    else:
        print("[完成] 所有时间步已成功导出")


if __name__ == "__main__":
    main()
