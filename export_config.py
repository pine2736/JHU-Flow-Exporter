"""
export_config.py - 数据导出配置文件

功能：
    集中管理数据导出的所有配置参数
    被 export_single_timestep.py 和 export_controller.py 导入

注意：
    此文件本身不运行，仅作为配置存储
"""

from dataclasses import dataclass, field
from typing import Tuple, Dict


@dataclass(frozen=True)
class ExportConfig:
    """数据导出配置类"""

    # ==================== JHU 数据库配置 ====================
    DATASET_TITLE: str = 'sabl2048high'
    AUTH_TOKEN: str = 'your-jhu-token-here'  # 从 https://turbulence.pha.jhu.edu/ 获取

    # ==================== 空间范围配置 ====================
    X_RANGE: Tuple[int, int] = (1, 25)
    Y_RANGE: Tuple[int, int] = (1, 25)
    Z_RANGE: Tuple[int, int] = (1, 25)

    # 步长（stride）
    X_STRIDE: int = 1
    Y_STRIDE: int = 1
    Z_STRIDE: int = 1
    T_STRIDE: int = 1

    # ==================== 时间步配置 ====================
    T_START: int = 1          # 起始时间步
    T_END: int = 10           # 结束时间步

    # ==================== 输出配置 ====================
    # 数据导出目标目录（相对路径或绝对路径）
    OUTPUT_DIR: str = './data'
    FILE_EXTENSION: str = '.h5'

    # ==================== 控制器配置 ====================
    # 检查间隔（秒）：控制器检查导出程序是否完成的间隔
    CHECK_INTERVAL: float = 5.0

    @property
    def status_file(self) -> str:
        """状态文件路径（相对于 OUTPUT_DIR）"""
        import os
        return os.path.join(self.OUTPUT_DIR, '.export_status.json')

    # ==================== 数据集物理参数 ====================
    DATASET_PHYSICS: Dict[str, Dict[str, float]] = field(default_factory=lambda: {
        'sabl2048high': {
            'domain_size': 400.0,
            'grid_points': 2048,
            'dx': 400.0 / 2048,
            'dy': 400.0 / 2048,
            'dz': 400.0 / 2048,
            'U_ref': 8.0,
            'Re_ref': 5e8,
        },
        'isotropic1024coarse': {
            'domain_size': 2 * 3.14159265,
            'grid_points': 1024,
            'dx': 2 * 3.14159265 / 1024,
            'dy': 2 * 3.14159265 / 1024,
            'dz': 2 * 3.14159265 / 1024,
            'U_ref': 1.0,
            'Re_ref': 1e4,
        },
        'channel': {
            'domain_size': 8 * 3.14159265,
            'grid_points': 2048,
            'dx': 8 * 3.14159265 / 2048,
            'dy': 2.0 / 512,
            'dz': 3 * 3.14159265 / 1536,
            'U_ref': 1.0,
            'Re_ref': 1e4,
        },
    })

    @property
    def grid_size(self) -> Tuple[int, int, int]:
        """计算网格尺寸"""
        nx = (self.X_RANGE[1] - self.X_RANGE[0]) // self.X_STRIDE + 1
        ny = (self.Y_RANGE[1] - self.Y_RANGE[0]) // self.Y_STRIDE + 1
        nz = (self.Z_RANGE[1] - self.Z_RANGE[0]) // self.Z_STRIDE + 1
        return (nx, ny, nz)

    @property
    def file_prefix(self) -> str:
        """生成文件前缀：{dataset}_{nx}x{ny}x{nz}_"""
        nx, ny, nz = self.grid_size
        return f"{self.DATASET_TITLE}_{nx}x{ny}x{nz}_"

    def get_output_filename(self, timestep: int) -> str:
        """
        获取指定时间步的输出文件名
        格式：{dataset}_{nx}x{ny}x{nz}_{0001}.h5
        例如：sabl2048high_25x25x25_0001.h5
        """
        return f"{self.file_prefix}{timestep:04d}{self.FILE_EXTENSION}"

    def get_output_filepath(self, timestep: int) -> str:
        """获取指定时间步的完整输出路径"""
        import os
        return os.path.join(self.OUTPUT_DIR, self.get_output_filename(timestep))


def print_config(config: ExportConfig):
    """打印配置信息"""
    print("=" * 60)
    print("数据导出配置")
    print("=" * 60)
    print(f"数据集: {config.DATASET_TITLE}")
    print(f"空间范围: X={config.X_RANGE}, Y={config.Y_RANGE}, Z={config.Z_RANGE}")
    print(f"时间范围: {config.T_START} ~ {config.T_END}")
    print(f"输出目录: {config.OUTPUT_DIR}")
    print("=" * 60)


if __name__ == "__main__":
    config = ExportConfig()
    print_config(config)
