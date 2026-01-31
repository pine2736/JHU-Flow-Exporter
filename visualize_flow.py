"""
visualize_flow.py - 3D流场快速可视化

功能：
    快速可视化 data/ 目录下所有 .h5 文件的三维流场
    使用 matplotlib 3D 切片视图，配色美观

用法：
    python visualize_flow.py                    # 可视化所有文件
    python visualize_flow.py --file xxx.h5     # 可视化指定文件
"""

import os
import sys
import argparse
import numpy as np
import matplotlib.pyplot as plt
from matplotlib import cm
from mpl_toolkits.mplot3d import Axes3D
import h5py


def load_flow_data(filepath: str) -> dict:
    """加载流场数据"""
    with h5py.File(filepath, 'r') as f:
        data = {
            'velocity': f['velocity'][:],
            'x': f['coordinates/x'][:],
            'y': f['coordinates/y'][:],
            'z': f['coordinates/z'][:],
        }
        if 'pressure' in f:
            data['pressure'] = f['pressure'][:]
        if 'timestep' in f:
            data['timestep'] = int(f['timestep'][()])
        else:
            data['timestep'] = 0
    return data


def visualize_3d_slices(data: dict, title: str, save_path: str = None):
    """
    3D切片可视化 - 显示三个正交切面的速度场
    """
    velocity = data['velocity']
    x, y, z = data['x'], data['y'], data['z']

    # 计算速度大小
    if velocity.ndim == 4:  # (nx, ny, nz, 3)
        vel_mag = np.sqrt(velocity[..., 0]**2 + velocity[..., 1]**2 + velocity[..., 2]**2)
    else:
        vel_mag = velocity

    nx, ny, nz = vel_mag.shape

    # 创建图形
    fig = plt.figure(figsize=(16, 5))
    fig.suptitle(title, fontsize=14, fontweight='bold')

    # 配色方案：使用 'coolwarm' 或 'RdYlBu_r'
    cmap = 'RdYlBu_r'
    vmin, vmax = vel_mag.min(), vel_mag.max()

    # 1. XY 切面 (z = 中间)
    ax1 = fig.add_subplot(131)
    z_mid = nz // 2
    im1 = ax1.imshow(vel_mag[:, :, z_mid].T, origin='lower', cmap=cmap,
                     extent=[x.min(), x.max(), y.min(), y.max()],
                     vmin=vmin, vmax=vmax, aspect='equal')
    ax1.set_xlabel('X', fontsize=11)
    ax1.set_ylabel('Y', fontsize=11)
    ax1.set_title(f'XY Plane (z={z[z_mid]:.2f})', fontsize=12)
    plt.colorbar(im1, ax=ax1, label='|U|', shrink=0.8)

    # 2. XZ 切面 (y = 中间)
    ax2 = fig.add_subplot(132)
    y_mid = ny // 2
    im2 = ax2.imshow(vel_mag[:, y_mid, :].T, origin='lower', cmap=cmap,
                     extent=[x.min(), x.max(), z.min(), z.max()],
                     vmin=vmin, vmax=vmax, aspect='equal')
    ax2.set_xlabel('X', fontsize=11)
    ax2.set_ylabel('Z', fontsize=11)
    ax2.set_title(f'XZ Plane (y={y[y_mid]:.2f})', fontsize=12)
    plt.colorbar(im2, ax=ax2, label='|U|', shrink=0.8)

    # 3. YZ 切面 (x = 中间)
    ax3 = fig.add_subplot(133)
    x_mid = nx // 2
    im3 = ax3.imshow(vel_mag[x_mid, :, :].T, origin='lower', cmap=cmap,
                     extent=[y.min(), y.max(), z.min(), z.max()],
                     vmin=vmin, vmax=vmax, aspect='equal')
    ax3.set_xlabel('Y', fontsize=11)
    ax3.set_ylabel('Z', fontsize=11)
    ax3.set_title(f'YZ Plane (x={x[x_mid]:.2f})', fontsize=12)
    plt.colorbar(im3, ax=ax3, label='|U|', shrink=0.8)

    plt.tight_layout()

    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches='tight', facecolor='white')
        print(f"  保存: {save_path}")

    plt.show()
    plt.close()


def visualize_3d_volume(data: dict, title: str, save_path: str = None):
    """
    3D体积可视化 - 使用等值面或散点
    """
    velocity = data['velocity']
    x, y, z = data['x'], data['y'], data['z']

    # 计算速度大小
    if velocity.ndim == 4:
        vel_mag = np.sqrt(velocity[..., 0]**2 + velocity[..., 1]**2 + velocity[..., 2]**2)
    else:
        vel_mag = velocity

    nx, ny, nz = vel_mag.shape

    # 下采样以加速显示
    step = max(1, min(nx, ny, nz) // 20)

    # 创建网格
    X, Y, Z = np.meshgrid(x[::step], y[::step], z[::step], indexing='ij')
    V = vel_mag[::step, ::step, ::step]

    # 创建图形
    fig = plt.figure(figsize=(10, 8))
    ax = fig.add_subplot(111, projection='3d')

    # 展平数据
    X_flat = X.flatten()
    Y_flat = Y.flatten()
    Z_flat = Z.flatten()
    V_flat = V.flatten()

    # 散点图，颜色表示速度大小
    scatter = ax.scatter(X_flat, Y_flat, Z_flat, c=V_flat, cmap='RdYlBu_r',
                        s=15, alpha=0.6, edgecolors='none')

    ax.set_xlabel('X', fontsize=11)
    ax.set_ylabel('Y', fontsize=11)
    ax.set_zlabel('Z', fontsize=11)
    ax.set_title(title, fontsize=14, fontweight='bold')

    cbar = plt.colorbar(scatter, ax=ax, shrink=0.6, pad=0.1)
    cbar.set_label('|U|', fontsize=11)

    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches='tight', facecolor='white')
        print(f"  保存: {save_path}")

    plt.show()
    plt.close()


def print_data_info(data: dict, filename: str):
    """打印数据信息"""
    velocity = data['velocity']
    print(f"\n文件: {filename}")
    print(f"  时间步: {data['timestep']}")
    print(f"  速度场 shape: {velocity.shape}")
    print(f"  坐标范围:")
    print(f"    X: [{data['x'].min():.4f}, {data['x'].max():.4f}]")
    print(f"    Y: [{data['y'].min():.4f}, {data['y'].max():.4f}]")
    print(f"    Z: [{data['z'].min():.4f}, {data['z'].max():.4f}]")

    if velocity.ndim == 4:
        vel_mag = np.sqrt(velocity[..., 0]**2 + velocity[..., 1]**2 + velocity[..., 2]**2)
    else:
        vel_mag = velocity
    print(f"  速度大小: [{vel_mag.min():.4f}, {vel_mag.max():.4f}]")

    if 'pressure' in data:
        print(f"  压力范围: [{data['pressure'].min():.4f}, {data['pressure'].max():.4f}]")


def main():
    # 获取脚本所在目录
    script_dir = os.path.dirname(os.path.abspath(__file__))
    default_data_dir = os.path.join(script_dir, 'data')

    parser = argparse.ArgumentParser(description='3D流场快速可视化')
    parser.add_argument('--file', '-f', type=str, help='指定单个文件')
    parser.add_argument('--dir', '-d', type=str,
                       default=default_data_dir,
                       help='数据目录')
    parser.add_argument('--mode', '-m', type=str, choices=['slice', '3d', 'both'],
                       default='slice', help='可视化模式')
    parser.add_argument('--save', '-s', action='store_true', help='保存图片')
    args = parser.parse_args()

    # 收集文件
    if args.file:
        files = [args.file]
    else:
        if not os.path.exists(args.dir):
            print(f"目录不存在: {args.dir}")
            return
        files = [os.path.join(args.dir, f) for f in os.listdir(args.dir)
                 if f.endswith('.h5')]
        files = sorted(files)

    if not files:
        print("未找到 .h5 文件")
        return

    print(f"找到 {len(files)} 个文件")

    for filepath in files:
        filename = os.path.basename(filepath)

        try:
            data = load_flow_data(filepath)
            print_data_info(data, filename)

            title = f"Flow Field: {filename}"

            save_path = None
            if args.save:
                save_path = filepath.replace('.h5', '_vis.png')

            if args.mode in ['slice', 'both']:
                visualize_3d_slices(data, title, save_path)

            if args.mode in ['3d', 'both']:
                save_path_3d = filepath.replace('.h5', '_3d.png') if args.save else None
                visualize_3d_volume(data, title, save_path_3d)

        except Exception as e:
            print(f"  [错误] {e}")
            continue


if __name__ == "__main__":
    main()
