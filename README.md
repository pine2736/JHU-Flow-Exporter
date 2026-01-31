# JHU-Flow-Exporter

从 JHU 湍流数据库 (Johns Hopkins Turbulence Database) 批量导出 3D 流场数据的工具。

## 功能特点

- **按时间步导出**：每个时间步生成独立的 HDF5 文件，避免单文件过大
- **断点续传**：自动检测已完成的时间步，支持中断后继续导出
- **数据验证**：导出后自动验证数据完整性（检查 NaN、Inf 等）
- **环境自适应**：自动检测本地/云端环境，加载对应的 JHU 库
- **可视化工具**：内置 3D 流场快速可视化脚本

## 文件结构

```
JHU-Flow-Exporter/
├── export_config.py          # 配置文件（数据集、范围、输出路径）
├── export_single_timestep.py # 单时间步导出程序
├── export_controller.py      # 控制器（批量导出、断点续传）
├── visualize_flow.py         # 3D 流场可视化
└── data/                     # 默认输出目录
```

## 快速开始

### 1. 配置参数

编辑 `export_config.py`：

```python
# JHU 数据库配置
DATASET_TITLE: str = 'sabl2048high'    # 数据集名称
AUTH_TOKEN: str = 'your-token-here'    # JHU 认证令牌

# 空间范围
X_RANGE: Tuple[int, int] = (1, 512)
Y_RANGE: Tuple[int, int] = (1, 512)
Z_RANGE: Tuple[int, int] = (1, 512)

# 时间范围
T_START: int = 1
T_END: int = 10

# 输出目录（绝对路径）
OUTPUT_DIR: str = r'/path/to/output'
```

### 2. 运行导出

```bash
# 查看导出计划（不执行）
python export_controller.py --dry-run

# 开始导出
python export_controller.py

# 指定时间范围
python export_controller.py --start 5 --end 10

# 导出单个时间步
python export_single_timestep.py --timestep 1
```

### 3. 可视化验证

```bash
# 可视化所有已导出的数据
python visualize_flow.py

# 可视化指定文件
python visualize_flow.py --file data/sabl2048high_512x512x512_0001.h5

# 3D 散点图模式
python visualize_flow.py --mode 3d

# 保存图片
python visualize_flow.py --save
```

## 输出格式

每个时间步生成一个 HDF5 文件，命名格式：

```
{数据集}_{nx}x{ny}x{nz}_{时间步:04d}.h5
```

例如：`sabl2048high_512x512x512_0001.h5`

文件内容：
- `velocity` - 速度场 (nx, ny, nz, 3)，float32
- `pressure` - 压力场 (nx, ny, nz)，float32
- `coordinates/x, y, z` - 坐标数组，float64
- `timestep` - 时间步编号
- `metadata/grid_shape` - 网格尺寸

## 支持的数据集

| 数据集 | 描述 | 网格 |
|--------|------|------|
| sabl2048high | 大气边界层湍流 | 2048³ |
| isotropic1024coarse | 各向同性湍流 | 1024³ |
| channel | 槽道湍流 | 2048×512×1536 |

## 依赖

- Python 3.8+
- numpy
- h5py
- matplotlib（可视化）
- giverny（云端）或 givernylocal（本地）

## 环境说明

程序会自动检测运行环境：
- **云端 (JHU SciServer)**：使用 `giverny` 库
- **本地**：使用 `givernylocal` 库

## License

MIT
