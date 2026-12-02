import sys
import os
import time
import serial
import serial.tools.list_ports
import numpy as np
import pyqtgraph as pg
from datetime import datetime
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QGridLayout, QLabel, QComboBox, QPushButton,
                             QFrame, QTextEdit, QMessageBox)
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QFont, QTextCursor, QIcon

# ========== Google Monet (Material You) 配色方案 ==========
MONET_STYLE = """
QMainWindow {
    background-color: #FFFBFE;
}
QFrame#Card {
    background-color: #FFFFFF;
    border: 1px solid #E6E1E5;
    border-radius: 16px;
    padding: 8px;
}
QLabel {
    color: #1C1B1F;
    font-family: 'Segoe UI', 'Roboto', 'Microsoft YaHei';
    font-size: 12px;
}
QLabel[heading="true"] {
    font-size: 13px;
    font-weight: bold;
    color: #6750A4;
}
QPushButton {
    background-color: #6750A4;
    color: white;
    border: none;
    border-radius: 25px;
    padding: 8px 20px;
    font-weight: 500;
    font-size: 12px;
    min-height: 30px;
}
QPushButton:hover {
    background-color: #7C6BB0;
}
QPushButton:pressed {
    background-color: #4F3B7A;
}
QPushButton:disabled {
    background-color: #CAC4D0;
    color: #7F7B82;
}
QComboBox {
    background-color: #F3EDF7;
    border: 1px solid #CAC4D0;
    border-radius: 12px;
    padding: 4px 8px;
    min-width: 120px;
    color: #1C1B1F;
}
QComboBox::drop-down {
    border: none;
    width: 20px;
}
QComboBox::down-arrow {
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 6px solid #6750A4;
    width: 0;
    height: 0;
    margin-right: 4px;
}
QComboBox QAbstractItemView {
    background-color: #F3EDF7;
    border: 1px solid #CAC4D0;
    border-radius: 8px;
    color: #6750A4;
    selection-background-color: #6750A4;
    selection-color: #1C1B1F;
}
QTextEdit {
    background-color: #F8F7FA;
    border: 1px solid #CAC4D0;
    border-radius: 12px;
    font-family: 'Consolas', monospace;
    font-size: 10px;
    padding: 4px;
    color: #1C1B1F;
}
"""

class PowerMonitorApp(QMainWindow):
    def __init__(self):
        super().__init__()
        icon_path = self.resource_path('ups.ico')
        self.setWindowIcon(QIcon(icon_path))

        self.setWindowTitle("不间断洞察 · UPSight")
        self.resize(550, 600)
        self.setMinimumSize(550, 600)
        self.setStyleSheet(MONET_STYLE)

        self.serial_port = None
        self.last_power_mode = None
        self.plot_history = [np.zeros(100) for _ in range(3)]

        self.init_ui()

        self.timer = QTimer()
        self.timer.timeout.connect(self.update_data)
        self.timer.start(1000)

    def resource_path(self, relative_path):
        try:
            base_path = sys._MEIPASS
        except Exception:
            base_path = os.path.abspath(".")
        return os.path.join(base_path, relative_path)

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(16)

        # 顶部控制栏
        top_bar = QHBoxLayout()
        top_bar.setSpacing(12)

        self.port_combo = QComboBox()
        self.refresh_ports()

        self.refresh_btn = QPushButton("刷新")
        self.refresh_btn.clicked.connect(self.refresh_ports)

        self.connect_btn = QPushButton("连接设备")
        self.connect_btn.clicked.connect(self.toggle_connection)

        port_label = QLabel("串口选择:")
        port_label.setStyleSheet("color: #6750A4;")
        top_bar.addWidget(port_label)
        top_bar.addWidget(self.port_combo)
        top_bar.addWidget(self.refresh_btn)
        top_bar.addWidget(self.connect_btn)
        top_bar.addStretch()
        main_layout.addLayout(top_bar)

        # 中部：图表+卡片
        content_layout = QHBoxLayout()
        content_layout.setSpacing(16)

        # 右侧三通道卡片
        right_column = QVBoxLayout()
        right_column.setSpacing(12)
        channel_colors = ["#6750A4", "#9A82DB", "#7D5260"]
        self.channels = []
        for i in range(3):
            group = self.create_data_group(f"通道 {i+1}", channel_colors[i])
            right_column.addLayout(group)
            self.channels.append(group)
        right_column.addStretch()
        right_widget = QWidget()
        right_widget.setLayout(right_column)
        right_widget.setFixedWidth(230)

        # 左侧曲线图
        graph_frame = QFrame()
        graph_frame.setObjectName("Card")
        graph_layout = QVBoxLayout(graph_frame)
        graph_layout.setContentsMargins(12, 12, 12, 12)

        self.graph_view = pg.GraphicsLayoutWidget()
        self.graph_view.setBackground('#FFFFFF')
        graph_layout.addWidget(self.graph_view)

        self.curves = []
        for i in range(3):
            p = self.graph_view.addPlot(row=i, col=0)
            p.showGrid(x=True, y=True, alpha=0.2)
            p.setLabel('left', f'Ch{i+1} 功率 (W)', color='#1C1B1F')
            p.setLabel('bottom', '时间 (s)', color='#1C1B1F')
            curve = p.plot(pen=pg.mkPen(color=channel_colors[i], width=2))
            self.curves.append(curve)

        content_layout.addWidget(graph_frame, 1)
        content_layout.addWidget(right_widget)
        main_layout.addLayout(content_layout, 1)

        # 底部状态与日志
        bottom_area = QHBoxLayout()
        bottom_area.setSpacing(16)

        status_card = QFrame()
        status_card.setObjectName("Card")
        status_card.setFixedHeight(90)
        st_grid = QGridLayout(status_card)
        st_grid.setContentsMargins(12, 8, 12, 8)
        st_grid.setVerticalSpacing(6)

        self.battery_label = self.create_status_label("电池电量: --%", "#6750A4")
        self.power_mode_label = self.create_status_label("供电模式: 待机", "#625B71")
        self.charge_mode_label = self.create_status_label("充电状态: 不在充电", "#0F7B6B")
        self.temp_label = self.create_status_label("温度状态: NTC检测到温度正常", "#2E6D4C")

        st_grid.addWidget(self.battery_label, 0, 0)
        st_grid.addWidget(self.power_mode_label, 1, 0)
        st_grid.addWidget(self.charge_mode_label, 0, 1)
        st_grid.addWidget(self.temp_label, 1, 1)

        bottom_area.addWidget(status_card, 2)

        # 日志文本框（增强调试）
        self.log_area = QTextEdit()
        self.log_area.setReadOnly(True)
        self.log_area.setFixedHeight(90)
        bottom_area.addWidget(self.log_area, 3)

        main_layout.addLayout(bottom_area)

    def create_data_group(self, name, color):
        layout = QVBoxLayout()
        layout.setSpacing(4)

        title = QLabel(name)
        title.setProperty("heading", True)
        title.setStyleSheet(f"color: {color};")

        frame = QFrame()
        frame.setObjectName("Card")
        inner = QVBoxLayout(frame)
        inner.setSpacing(2)

        v_label = QLabel("电压: 0.00 V")
        a_label = QLabel("电流: 0.00 A")
        p_label = QLabel("功率: 0.00 W")
        for lb in [v_label, a_label, p_label]:
            lb.setFont(QFont("Consolas", 11, QFont.Weight.Bold))
            lb.setStyleSheet("color: #6750A4;")
            inner.addWidget(lb)

        layout.addWidget(title)
        layout.addWidget(frame)

        layout.v_label = v_label
        layout.a_label = a_label
        layout.p_label = p_label
        return layout

    def create_status_label(self, text, color):
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color: {color}; font-weight: 600; font-size: 12px;")
        return lbl

    def refresh_ports(self):
        self.port_combo.clear()
        ports = [p.device for p in serial.tools.list_ports.comports()]
        if ports:
            self.port_combo.addItems(ports)
        else:
            self.port_combo.addItem("无设备")

    def toggle_connection(self):
        if self.serial_port and self.serial_port.is_open:
            self.serial_port.close()
            self.serial_port = None
            self.connect_btn.setText("连接设备")
            self.port_combo.setEnabled(True)
            self.refresh_btn.setEnabled(True)
            self.log_message("串口已断开")
        else:
            port = self.port_combo.currentText()
            if port == "无设备":
                QMessageBox.warning(self, "警告", "没有可用的串口设备")
                return
            try:
                self.serial_port = serial.Serial(
                    port=port,
                    baudrate=9600,
                    timeout=1
                )
                if self.serial_port.is_open:
                    self.connect_btn.setText("断开设备")
                    self.port_combo.setEnabled(False)
                    self.refresh_btn.setEnabled(False)
                    self.log_message(f"已连接到 {port}")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"无法打开串口 {port}\n{str(e)}")
                self.serial_port = None

    def log_message(self, msg):
        """向日志区域添加带时间戳的消息"""
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_area.append(f"[{ts}] {msg}")
        self.log_area.moveCursor(QTextCursor.MoveOperation.End)

    def parse_response(self, data):
        """
        解析设备返回的字符串，格式示例：
        "CH1电压:12000;CH1电流:20;CH2电压:17004;CH2电流:29;CH3电压:20216;CH3电流:90;电池电量:71;恒压充电;NTC低温"
        返回字典，解析失败时返回 None 并记录错误。
        """
        self.log_message(f"原始数据: {repr(data)}")

        # 初始化数值
        v1 = a1 = v2 = a2 = v3 = a3 = battery = None
        charge_state = None
        temp_state = None

        # 按分号分割
        parts = data.split(';')
        for part in parts:
            part = part.strip()
            if not part:
                continue
            if ':' in part:
                # 键值对
                key, value = part.split(':', 1)
                value = value.strip()
                try:
                    if key == 'CH1电压':
                        v1 = int(value)
                    elif key == 'CH1电流':
                        a1 = int(value)
                    elif key == 'CH2电压':
                        v2 = int(value)
                    elif key == 'CH2电流':
                        a2 = int(value)
                    elif key == 'CH3电压':
                        v3 = int(value)
                    elif key == 'CH3电流':
                        a3 = int(value)
                    elif key == '电池电量':
                        battery = int(value)
                    # 忽略其他可能的键
                except ValueError:
                    self.log_message(f"数值转换错误: {key}={value}")
                    return None
            else:
                # 状态字符串
                if part in ["涓流充电", "恒流充电", "恒压充电", "不在充电"]:
                    charge_state = part
                elif part in ["NTC高温", "NTC中温", "NTC正常", "NTC低温"]:
                    temp_state = part
                # 忽略其他未知字符串

        # 检查必要的数值是否都存在
        if None in [v1, a1, v2, a2, v3, a3, battery]:
            missing = []
            if v1 is None: missing.append('CH1电压')
            if a1 is None: missing.append('CH1电流')
            if v2 is None: missing.append('CH2电压')
            if a2 is None: missing.append('CH2电流')
            if v3 is None: missing.append('CH3电压')
            if a3 is None: missing.append('CH3电流')
            if battery is None: missing.append('电池电量')
            self.log_message(f"缺少必要数据: {', '.join(missing)}")
            return None

        if charge_state is None:
            charge_state = "不在充电"
            self.log_message("警告: 未识别充电状态，使用默认值")
        if temp_state is None:
            temp_state = "NTC正常"
            self.log_message("警告: 未识别温度状态，使用默认值")

        return {
            'v1': v1, 'a1': a1, 'v2': v2, 'a2': a2, 'v3': v3, 'a3': a3,
            'battery': battery,
            'charge_state': charge_state,
            'temp_state': temp_state
        }

    def update_data(self):
        if self.serial_port and self.serial_port.is_open:
            try:
                # 清空输入缓冲区
                self.serial_port.reset_input_buffer()
                # 发送指令
                self.serial_port.write(b'UPS\r\n')
                # 等待设备响应
                time.sleep(0.2)
                # 读取所有可用数据（最多 512 字节）
                response_bytes = self.serial_port.read(512)
                if not response_bytes:
                    self.log_message("无数据返回")
                    return

                response = response_bytes.decode('utf-8', errors='ignore').strip()
                if not response:
                    self.log_message("返回空数据")
                    return

                parsed = self.parse_response(response)
                if parsed is None:
                    return  # 解析失败已记录日志

                # 更新界面
                for i, (v_mv, a_ma) in enumerate([(parsed['v1'], parsed['a1']),
                                                   (parsed['v2'], parsed['a2']),
                                                   (parsed['v3'], parsed['a3'])]):
                    v_val = v_mv / 1000.0
                    a_val = a_ma / 1000.0
                    p_val = v_val * a_val
                    self.channels[i].v_label.setText(f"电压: {v_val:.3f} V")
                    self.channels[i].a_label.setText(f"电流: {a_val:.3f} A")
                    self.channels[i].p_label.setText(f"功率: {p_val:.3f} W")

                    # 更新曲线
                    self.plot_history[i][:-1] = self.plot_history[i][1:]
                    self.plot_history[i][-1] = p_val
                    self.curves[i].setData(self.plot_history[i])

                battery = parsed['battery']
                self.battery_label.setText(f"电池电量: {battery}%")

                charge_state = parsed['charge_state']
                charge_colors = {
                    "涓流充电": "#4A90E2",
                    "恒流充电": "#0F7B6B",
                    "恒压充电": "#FFB300",
                    "不在充电": "#757575"
                }
                self.charge_mode_label.setText(f"充电状态: {charge_state}")
                self.charge_mode_label.setStyleSheet(
                    f"color: {charge_colors.get(charge_state, '#757575')}; font-weight: 600; font-size: 12px;"
                )

                temp_state = parsed['temp_state']
                temp_colors = {
                    "NTC高温": "#B3261E",
                    "NTC中温": "#FF8A4C",
                    "NTC正常": "#2E6D4C",
                    "NTC低温": "#1565C0"
                }
                self.temp_label.setText(f"温度状态: {temp_state}")
                self.temp_label.setStyleSheet(
                    f"color: {temp_colors.get(temp_state, '#2E6D4C')}; font-weight: 600; font-size: 12px;"
                )

                # 供电模式推断
                if charge_state == "不在充电":
                    curr_mode = "储能电源模式"
                else:
                    curr_mode = "变换电源模式"
                if self.last_power_mode and self.last_power_mode != curr_mode:
                    self.log_message(f"供电模式变为: {curr_mode}")
                self.power_mode_label.setText(f"供电模式: {curr_mode}")
                self.last_power_mode = curr_mode

            except Exception as e:
                self.log_message(f"串口错误: {str(e)}")
        # 未连接串口时不执行任何操作

    def closeEvent(self, event):
        if self.serial_port and self.serial_port.is_open:
            self.serial_port.close()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = PowerMonitorApp()
    window.show()
    sys.exit(app.exec())