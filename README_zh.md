<h1 align="center">JHU 湍流数据库流场导出工具</h1>

<p align="center">一条命令，把约翰斯·霍普金斯湍流数据库中任意大小的流场导出为 HDF5</p>

<p align="center">
  <a href="#快速开始">快速开始</a> · <a href="#它替你处理的事">它替你处理的事</a> · <a href="#文件结构">文件结构</a> · <a href="README.md">English</a>
</p>

<p align="center"><img src="docs/demo.gif" width="860" alt="各向同性湍流立方体逐块下载，涡管随之长出"></p>

<p align="center"><sub>一次真实导出的回放（公开测试密钥）：共 256 次请求，实际用时约九分钟。图中涡管由下载好的速度场另外画出（<i>Q</i> 判据，按速度大小着色）。</sub></p>

[约翰斯·霍普金斯湍流数据库](https://turbulence.pha.jhu.edu/)（JHTDB）存有大量直接数值模拟和大涡模拟结果，体积大到无法整体下载。官方 Python 库每次只返回一块数据，而且限制大小。这个工具把它变成完整的导出流程：给出需要的范围，每个时间步得到一个检查过的文件，可直接用于训练模型或后处理。

## 快速开始

```bash
pip install .

python -m jhu_flow info channel                        # 变量、网格、时间步数
python -m jhu_flow export isotropic1024coarse \
    --x 1 64 --y 1 64 --z 512 512 --t 1 2 -o data      # 每个时间步一个 HDF5 文件
python -m jhu_flow check data/*.h5                     # 检查缺块、坏值和坐标
python -m jhu_flow plot data/isotropic1024coarse_t0001.h5
```

用公开的测试密钥即可直接运行，每次请求上限为 4096 个网格点。要导出更大的数据，请向 JHTDB [申请自己的密钥](https://turbulence.pha.jhu.edu/authtoken.aspx)，再用 `python -m jhu_flow login` 保存一次。密钥只存在本机用户目录下，仅本人可读，报错信息中也会自动抹去。也可以用环境变量 `JHTDB_TOKEN`。

加 `--dry-run` 可以先看需要多少次请求；`--var velocity pressure` 同时导出多个变量；`--stride 4 4 4` 每隔 4 个点取一个。

换个数据集，命令不变，网格和单位随数据集而定：

<p align="center"><img src="docs/slices.png" width="840" alt="用本工具导出的各向同性湍流、大气边界层和槽道流切面"></p>

## 它替你处理的事

- **大小限制。** 大范围自动拆成服务器能接受的小块，下载后直接写到对应位置，内存里始终只有一块。同一切面一次下载和拆成四块下载，结果逐位相同。
- **中断。** 每一块写入硬盘后才记为完成。重新运行同一条命令，只补下缺少的部分。断线和服务器错误会间隔重试；参数写错则立即停止并说明原因。
- **网格。** 坐标直接取自数据库，不按均匀间距假设。槽道流壁面法向的拉伸网格、大气边界层的交错网格（竖直速度比水平速度高半格）都能正确保留。
- **检查。** `check` 会报告缺块、非有限值和次序错误的坐标，并给出每个分量的均值和标准差。

**在 SciServer 云端运行。** 在 SciServer 容器中，工具会改用预装的 `giverny` 库直接读取文件，单次请求也更大。两个库接口相同；目前这一版我只在本地电脑上运行过。

## 文件结构

`isotropic1024coarse_t0001.h5` 中每个变量一个组：

| 条目 | 内容 |
|---|---|
| `velocity/data` | `float32`，次序为 (*z*, *y*, *x*, 分量) |
| `velocity/xcoor`、`ycoor`、`zcoor` | 坐标；交错网格为 `zcoor_uv` 和 `zcoor_w` |
| `velocity/done` | 各块是否已写入 |
| 文件属性 | 数据集、时间步、范围和步长 |

```python
import h5py
with h5py.File("data/isotropic1024coarse_t0001.h5") as f:
    u = f["velocity/data"][..., 0]      # (z, y, x)
    x = f["velocity/xcoor"][:]
```

## 测试

`python -m pytest` 用模拟数据库离线运行：检验拆分不重不漏、中断后能继续、不会覆盖已有文件。`python -m pytest -m live` 在真实服务器上重复“拆分与整块一致”的比较。

## 致谢

数据和访问接口来自 [Johns Hopkins Turbulence Databases](https://turbulence.pha.jhu.edu/) 及其官方库 [giverny](https://github.com/sciserver/giverny)。使用数据时请按[官网说明](https://turbulence.pha.jhu.edu/citing.aspx)引用。代码以 [MIT 许可](LICENSE)发布。
