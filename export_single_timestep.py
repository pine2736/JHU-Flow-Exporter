"""
export_single_timestep.py - 单时间步数据导出程序

功能：
    从JHU湍流数据库导出单个时间步的3D流场数据
    每次运行只导出一个时间步，导出完成后程序退出
    通过状态文件与控制器通信
    自动检测运行环境（本地/云端）并加载对应的库

用法：
    python export_single_timestep.py --timestep 1
    python export_single_timestep.py --timestep 5 --output-dir /path/to/output

输出：
    单个 .h5 文件，命名格式：{dataset}_{nx}x{ny}x{nz}_{0001}.h5
    包含：velocity(nx, ny, nz, 3), pressure(nx, ny, nz), x, y, z, timestep
"""

import numpy as np
import os
import sys
import json
import argparse
from datetime import datetime

# 获取当前脚本所在目录
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# 添加路径以导入 givernylocal（本地环境）
sys.path.append(os.path.join(SCRIPT_DIR, '..', '3D_Flow_Slice_Reconstruction'))

try:
    import h5py
except ImportError:
    print("[错误] h5py 未安装，请运行: pip install h5py")
    sys.exit(1)

from export_config import ExportConfig

# ==================== 自动检测并加载 JHU 库 ====================
# 云端环境使用 giverny，本地环境使用 givernylocal
GIVERNY_MODULE = None
ENVIRONMENT = None

try:
    # 尝试加载云端库 (giverny)
    from giverny.turbulence_dataset import turb_dataset
    from giverny.turbulence_toolkit import getCutout
    GIVERNY_MODULE = 'giverny'
    ENVIRONMENT = 'cloud'
    print("[环境] 检测到云端环境，使用 giverny 库")
except ImportError:
    try:
        # 尝试加载本地库 (givernylocal)
        from givernylocal.turbulence_dataset import turb_dataset
        from givernylocal.turbulence_toolkit import getCutout
        GIVERNY_MODULE = 'givernylocal'
        ENVIRONMENT = 'local'
        print("[环境] 检测到本地环境，使用 givernylocal 库")
    except ImportError:
        print("[错误] 无法加载 JHU 湍流数据库库")
        print("  - 云端环境需要 giverny")
        print("  - 本地环境需要 givernylocal")
        sys.exit(1)


def update_status(status_file: str, status: dict):
    """更新状态文件"""
    os.makedirs(os.path.dirname(status_file), exist_ok=True)
    with open(status_file, 'w', encoding='utf-8') as f:
        json.dump(status, f, indent=2, ensure_ascii=False)


def download_single_timestep(config: ExportConfig, timestep: int):
    """
    下载单个时间步的数据

    Args:
        config: 导出配置
        timestep: 时间步编号

    Returns:
        tuple: (velocity_data, pressure_data, coordinates)
    """
    # turb_dataset 和 getCutout 已在模块顶部导入

    print(f"\n连接 JHU 数据库...")
    dataset = turb_dataset(
        dataset_title=config.DATASET_TITLE,
        output_path=config.OUTPUT_DIR,
        auth_token=config.AUTH_TOKEN
    )
    print("连接成功")

    # 准备参数 - 单个时间步
    ranges = np.array([
        config.X_RANGE,
        config.Y_RANGE,
        config.Z_RANGE,
        (timestep, timestep)  # 单个时间步
    ])
    strides = np.array([
        config.X_STRIDE,
        config.Y_STRIDE,
        config.Z_STRIDE,
        config.T_STRIDE
    ])

    # 下载 velocity
    print(f"下载 velocity (t={timestep})...")
    velocity_result = getCutout(dataset, 'velocity', ranges, strides)
    print("[OK] velocity 数据已获取")

    # 下载 pressure
    print(f"下载 pressure (t={timestep})...")
    pressure_result = getCutout(dataset, 'pressure', ranges, strides)
    print("[OK] pressure 数据已获取")

    return velocity_result, pressure_result


def save_single_timestep_hdf5(velocity_result, pressure_result, output_path: str,
                               timestep: int, config: ExportConfig):
    """
    保存单个时间步的数据到 HDF5 文件

    Args:
        velocity_result: xarray Dataset
        pressure_result: xarray Dataset
        output_path: 输出文件路径
        timestep: 时间步编号
        config: 导出配置

    Returns:
        str: 保存的文件路径
    """
    print(f"\n保存 HDF5 文件: {output_path}")

    # 提取 velocity 数据
    velocity_key = f'velocity_{timestep}'
    if velocity_key not in velocity_result.data_vars:
        # 尝试查找任何 velocity 键
        velocity_keys = [k for k in velocity_result.data_vars.keys() if k.startswith('velocity_')]
        if not velocity_keys:
            raise ValueError(f"未找到 velocity 数据")
        velocity_key = velocity_keys[0]

    data_arr = velocity_result[velocity_key]
    data = data_arr.values
    dims = data_arr.dims

    # 推断维度索引
    x_idx = dims.index('xcoor') if 'xcoor' in dims else 2
    y_idx = dims.index('ycoor') if 'ycoor' in dims else 1
    z_idx = dims.index('zcoor') if 'zcoor' in dims else 0

    # 转置为 (x, y, z, comp)
    velocity_3d = np.transpose(data, (x_idx, y_idx, z_idx, 3))
    nx, ny, nz, _ = velocity_3d.shape

    # 获取物理参数
    physics = config.DATASET_PHYSICS.get(config.DATASET_TITLE, {})
    dx = physics.get('dx', 1.0)
    dy = physics.get('dy', 1.0)
    dz = physics.get('dz', 1.0)

    # 获取坐标
    if 'xcoor' in velocity_result.coords:
        x = velocity_result.coords['xcoor'].values
    else:
        x = np.arange(nx) * dx

    if 'ycoor' in velocity_result.coords:
        y = velocity_result.coords['ycoor'].values
    else:
        y = np.arange(ny) * dy

    if 'zcoor' in velocity_result.coords:
        z = velocity_result.coords['zcoor'].values
    else:
        z = np.arange(nz) * dz

    # 处理压力
    pressure_key = f'pressure_{timestep}'
    if pressure_key not in pressure_result.data_vars:
        pressure_keys = [k for k in pressure_result.data_vars.keys() if k.startswith('pressure_')]
        if pressure_keys:
            pressure_key = pressure_keys[0]

    if pressure_key in pressure_result.data_vars:
        p_data = pressure_result[pressure_key].values
        p_dims = pressure_result[pressure_key].dims

        if len(p_dims) == 3:
            px_idx = p_dims.index('xcoor') if 'xcoor' in p_dims else 2
            py_idx = p_dims.index('ycoor') if 'ycoor' in p_dims else 1
            pz_idx = p_dims.index('zcoor') if 'zcoor' in p_dims else 0
            pressure_3d = np.transpose(p_data, (px_idx, py_idx, pz_idx))
        else:
            pressure_3d = np.squeeze(p_data)
    else:
        pressure_3d = None

    # 保存 HDF5
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    with h5py.File(output_path, 'w') as f:
        # velocity: (nx, ny, nz, 3)
        f.create_dataset('velocity', data=velocity_3d.astype(np.float32),
                        compression='gzip', compression_opts=4, shuffle=True)

        # 坐标
        f.create_dataset('coordinates/x', data=x.astype(np.float64))
        f.create_dataset('coordinates/y', data=y.astype(np.float64))
        f.create_dataset('coordinates/z', data=z.astype(np.float64))

        # 时间步
        f.create_dataset('timestep', data=timestep)

        # 网格形状
        f.create_dataset('metadata/grid_shape', data=np.array([nx, ny, nz]))

        # 压力
        if pressure_3d is not None:
            f.create_dataset('pressure', data=pressure_3d.astype(np.float32),
                            compression='gzip', compression_opts=4, shuffle=True)

        # 元数据
        f.attrs['format_version'] = '3.0'
        f.attrs['export_time'] = datetime.now().isoformat()
        f.attrs['timestep'] = timestep
        f.attrs['dataset_title'] = config.DATASET_TITLE
        f.attrs['units'] = 'coordinates:m, velocity:m/s, pressure:m^2/s^2'

    file_size_mb = os.path.getsize(output_path) / (1024 * 1024)
    print(f"  文件大小: {file_size_mb:.2f} MB")
    print(f"  数据维度: velocity[{nx}, {ny}, {nz}, 3]")

    return output_path


def verify_data(filepath: str) -> dict:
    """
    验证导出的数据完整性

    Args:
        filepath: HDF5 文件路径

    Returns:
        dict: 验证结果
    """
    result = {
        'valid': False,
        'filepath': filepath,
        'errors': [],
        'info': {}
    }

    if not os.path.exists(filepath):
        result['errors'].append(f"文件不存在: {filepath}")
        return result

    try:
        with h5py.File(filepath, 'r') as f:
            # 检查必要的数据集
            required_datasets = ['velocity', 'coordinates/x', 'coordinates/y', 'coordinates/z', 'timestep']
            for ds in required_datasets:
                if ds not in f:
                    result['errors'].append(f"缺少数据集: {ds}")

            if result['errors']:
                return result

            # 获取数据信息
            velocity = f['velocity']
            result['info']['velocity_shape'] = velocity.shape
            result['info']['velocity_dtype'] = str(velocity.dtype)

            # 检查数据是否有 NaN 或 Inf
            vel_data = velocity[:]
            if np.any(np.isnan(vel_data)):
                result['errors'].append("velocity 包含 NaN 值")
            if np.any(np.isinf(vel_data)):
                result['errors'].append("velocity 包含 Inf 值")

            # 检查压力（如果存在）
            if 'pressure' in f:
                pressure = f['pressure']
                result['info']['pressure_shape'] = pressure.shape
                p_data = pressure[:]
                if np.any(np.isnan(p_data)):
                    result['errors'].append("pressure 包含 NaN 值")
                if np.any(np.isinf(p_data)):
                    result['errors'].append("pressure 包含 Inf 值")

            # 获取时间步
            result['info']['timestep'] = int(f['timestep'][()])

            # 获取坐标范围
            x = f['coordinates/x'][:]
            y = f['coordinates/y'][:]
            z = f['coordinates/z'][:]
            result['info']['x_range'] = [float(x.min()), float(x.max())]
            result['info']['y_range'] = [float(y.min()), float(y.max())]
            result['info']['z_range'] = [float(z.min()), float(z.max())]

    except Exception as e:
        result['errors'].append(f"读取文件失败: {str(e)}")
        return result

    if not result['errors']:
        result['valid'] = True

    return result


def main():
    parser = argparse.ArgumentParser(description='导出单个时间步的3D流场数据')
    parser.add_argument('--timestep', '-t', type=int, required=True, help='时间步编号')
    parser.add_argument('--output-dir', type=str, help='输出目录（覆盖配置）')
    parser.add_argument('--no-verify', action='store_true', help='跳过数据验证')
    args = parser.parse_args()

    config = ExportConfig()

    # 覆盖输出目录
    if args.output_dir:
        from dataclasses import replace
        config = replace(config, OUTPUT_DIR=args.output_dir)

    timestep = args.timestep
    output_path = config.get_output_filepath(timestep)

    print("=" * 60)
    print(f"导出单时间步数据: t={timestep}")
    print("=" * 60)
    print(f"数据集: {config.DATASET_TITLE}")
    print(f"空间范围: X={config.X_RANGE}, Y={config.Y_RANGE}, Z={config.Z_RANGE}")
    print(f"输出文件: {output_path}")

    # 更新状态：开始导出
    update_status(config.status_file, {
        'status': 'exporting',
        'timestep': timestep,
        'start_time': datetime.now().isoformat(),
        'output_path': output_path
    })

    try:
        # 下载数据
        velocity_result, pressure_result = download_single_timestep(config, timestep)

        # 保存数据
        save_single_timestep_hdf5(velocity_result, pressure_result, output_path, timestep, config)

        # 验证数据
        if not args.no_verify:
            print("\n验证数据完整性...")
            verify_result = verify_data(output_path)

            if verify_result['valid']:
                print("[OK] 数据验证通过")
                print(f"  velocity shape: {verify_result['info']['velocity_shape']}")
            else:
                print("[错误] 数据验证失败:")
                for err in verify_result['errors']:
                    print(f"  - {err}")
                update_status(config.status_file, {
                    'status': 'failed',
                    'timestep': timestep,
                    'error': verify_result['errors'],
                    'end_time': datetime.now().isoformat()
                })
                sys.exit(1)

        # 更新状态：完成
        update_status(config.status_file, {
            'status': 'completed',
            'timestep': timestep,
            'output_path': output_path,
            'end_time': datetime.now().isoformat(),
            'valid': True
        })

        print(f"\n[成功] 时间步 {timestep} 导出完成")

    except Exception as e:
        print(f"\n[失败] {e}")
        update_status(config.status_file, {
            'status': 'failed',
            'timestep': timestep,
            'error': str(e),
            'end_time': datetime.now().isoformat()
        })
        raise


if __name__ == "__main__":
    main()
