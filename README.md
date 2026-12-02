# UPS 串口监控上位机

基于 **PyQt6 + pyqtgraph** 的 UPS 串口监控工具，通过串口发送 `UPS` 指令并实时解析设备返回的数据，绘制电压/电流/功率等曲线。

## 功能

- 自动扫描并选择串口，支持波特率配置
- 定时发送 `UPS\r\n` 查询指令，接收并解析设备响应
- 实时曲线显示（pyqtgraph）与数据日志输出
- Google Material You（Monet）风格界面
- 支持 PyInstaller 打包为单文件 exe

## 文件说明

| 文件 | 说明 |
| --- | --- |
| `ups.py` | 主程序，完整功能版本 |
| `ups_v1.py` | 早期版本，保留作为参考 |
| `ck.py` | 串口连通性测试脚本 |
| `ups.spec` | PyInstaller 打包配置 |
| `ups.ico` | 程序图标 |

## 环境要求

- Python 3.9+
- Windows（串口名形如 `COM30`，Linux 下需改为 `/dev/ttyUSB0` 等）

安装依赖：

```bash
pip install PyQt6 pyqtgraph pyserial numpy
```

## 运行

```bash
python ups.py
```

## 打包

```bash
pyinstaller ups.spec
```

生成的 `dist/ups.exe` 可直接运行（打包产物未纳入版本库）。

## 说明

`ck.py` 中的串口号为示例值（`COM30`），使用前请按实际设备修改。
