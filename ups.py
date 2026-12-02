import sys
import os
import serial
import serial.tools.list_ports
import random
import numpy as np
import pyqtgraph as pg
from datetime import datetime
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QGridLayout, QLabel, QComboBox, QPushButton,
                             QFrame, QTextEdit)
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QFont, QTextCursor, QIcon

# ========== Google Monet (Material You) 配色方案 ==========
# 定义全局样式表，模仿 Material You 设计风格
MONET_STYLE = """
QMainWindow {
    background-color: #FFFBFE;   /* 主窗口背景色 */
}
QFrame#Card {
    background-color: #FFFFFF;   /* 卡片背景 */
    border: 1px solid #E6E1E5;   /* 边框 */
    border-radius: 16px;         /* 圆角 */
    padding: 8px;                /* 内边距 */
}
QLabel {
    color: #1C1B1F;              /* 文字主色 */
    font-family: 'Segoe UI', 'Roboto', 'Microsoft YaHei';
    font-size: 12px;
}
QLabel[heading="true"] {         /* 标题标签（通过属性选择器） */
    font-size: 13px;
    font-weight: bold;
    color: #6750A4;              /* 强调色 */
}
QPushButton {
    background-color: #6750A4;    /* 按钮背景色 */
    color: white;
    border: none;
    border-radius: 25px;          /* 大圆角胶囊按钮 */
    padding: 8px 20px;
    font-weight: 500;
    font-size: 12px;
    min-height: 30px;             /* 固定高度保证圆角效果 */
}
QPushButton:hover {
    background-color: #7C6BB0;     /* 悬停颜色 */
}
QPushButton:pressed {
    background-color: #4F3B7A;     /* 按下颜色 */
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
QComboBox::down-arrow {            /* 自定义下拉箭头（三角形） */
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 6px solid #6750A4;
    width: 0;
    height: 0;
    margin-right: 4px;
}
QComboBox QAbstractItemView {      /* 下拉列表样式 */
    background-color: #F3EDF7;
    border: 1px solid #CAC4D0;
    border-radius: 8px;
    color: #6750A4;
    selection-background-color: #6750A4;  /* 选中项背景 */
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
    """主应用程序窗口，模拟UPS（不间断电源）监控界面"""
    def __init__(self):
        super().__init__()
        # ---------- 设置窗口图标 ----------
        # 使用 resource_path 确保图标在开发环境和打包后都能找到
        icon_path = self.resource_path('ups.ico')   # 图标文件名为 ups.ico
        self.setWindowIcon(QIcon(icon_path))

        # 窗口基本设置
        self.setWindowTitle("不间断洞察 · UPSight")
        self.resize(550, 600)          # 初始窗口大小
        self.setMinimumSize(550, 600)   # 最小窗口大小
        self.setStyleSheet(MONET_STYLE) # 应用样式表

        # 成员变量初始化
        self.ser = None                 # 串口对象（当前未实际使用，预留）
        # 存储三个通道的历史功率数据，每个通道100个点，初始为0
        self.plot_history = [np.zeros(100) for _ in range(3)]
        self.last_power_mode = None     # 上一次的供电模式，用于检测变化并记录日志

        # 初始化用户界面
        self.init_ui()
        # 创建定时器，每1000毫秒（1秒）调用 update_data 刷新模拟数据
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_data)
        self.timer.start(1000)

    def resource_path(self, relative_path):
        """
        获取资源的绝对路径，兼容开发环境和 PyInstaller 打包后的 _MEIPASS 临时路径。
        :param relative_path: 相对于主程序目录或 _MEIPASS 的文件路径
        :return: 绝对路径字符串
        """
        try:
            # PyInstaller 创建临时文件夹，将路径存储在 _MEIPASS 中
            base_path = sys._MEIPASS
        except Exception:
            # 正常开发环境，使用当前脚本所在目录
            base_path = os.path.abspath(".")
        return os.path.join(base_path, relative_path)

    def init_ui(self):
        """构建用户界面：顶部控制栏、中间图表+数据卡片、底部状态栏+日志"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(16, 16, 16, 16)  # 整体边距
        main_layout.setSpacing(16)                      # 控件间距

        # ---------- 顶部：串口控制栏 ----------
        top_bar = QHBoxLayout()
        top_bar.setSpacing(12)
        self.port_combo = QComboBox()
        self.refresh_ports()               # 填充可用串口
        self.connect_btn = QPushButton("选择设备")  # 按钮目前无实际功能，可扩展

        port_label = QLabel("串口选择:")
        port_label.setStyleSheet("color: #6750A4;")
        top_bar.addWidget(port_label)
        
        top_bar.addWidget(self.port_combo)
        top_bar.addWidget(self.connect_btn)
        top_bar.addStretch()                # 右侧弹性空间，保持左对齐
        main_layout.addLayout(top_bar)

        # ---------- 中部：图表（左） + 数据卡片（右） ----------
        content_layout = QHBoxLayout()
        content_layout.setSpacing(16)

        # 右侧：三通道卡片区（固定宽度230px）
        right_column = QVBoxLayout()
        right_column.setSpacing(12)
        channel_colors = ["#6750A4", "#9A82DB", "#7D5260"]  # 每个通道的主题色
        self.channels = []
        for i in range(3):
            group = self.create_data_group(f"通道 {i+1}", channel_colors[i])
            right_column.addLayout(group)
            self.channels.append(group)      # 保存以便更新数据
        right_column.addStretch()             # 上方占满后弹性留白

        right_widget = QWidget()
        right_widget.setLayout(right_column)
        right_widget.setFixedWidth(230)       # 固定宽度

        # 左侧：实时功率曲线图（自动拉伸占据剩余空间）
        graph_frame = QFrame()
        graph_frame.setObjectName("Card")     # 应用卡片样式
        graph_layout = QVBoxLayout(graph_frame)
        graph_layout.setContentsMargins(12, 12, 12, 12)

        self.graph_view = pg.GraphicsLayoutWidget()
        self.graph_view.setBackground('#FFFFFF')  # 白色背景
        graph_layout.addWidget(self.graph_view)

        # 创建三个曲线图，每个占用一行
        self.curves = []
        for i in range(3):
            p = self.graph_view.addPlot(row=i, col=0)  # 第i行第0列
            p.showGrid(x=True, y=True, alpha=0.2)      # 显示网格，透明度0.2
            p.setLabel('left', f'Ch{i+1} 功率 (W)', color='#1C1B1F')
            p.setLabel('bottom', '时间 (s)', color='#1C1B1F')
            curve = p.plot(pen=pg.mkPen(color=channel_colors[i], width=2))
            self.curves.append(curve)

        content_layout.addWidget(graph_frame, 1)   # 左侧图表拉伸因子1
        content_layout.addWidget(right_widget)     # 右侧卡片固定宽度
        main_layout.addLayout(content_layout, 1)   # 中间区域拉伸因子1

        # ---------- 底部：状态与日志栏 ----------
        bottom_area = QHBoxLayout()
        bottom_area.setSpacing(16)

        # 状态卡片（显示电池、供电模式、充电状态、温度）
        status_card = QFrame()
        status_card.setObjectName("Card")
        status_card.setFixedHeight(90)             # 固定高度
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

        bottom_area.addWidget(status_card, 2)      # 状态卡片拉伸因子2

        # 日志文本框（显示模式变化记录）
        self.log_area = QTextEdit()
        self.log_area.setReadOnly(True)
        self.log_area.setFixedHeight(90)
        bottom_area.addWidget(self.log_area, 3)    # 日志拉伸因子3

        main_layout.addLayout(bottom_area)

    def create_data_group(self, name, color):
        """
        创建一个通道的数据显示组，包含标题卡片和电压、电流、功率标签。
        :param name: 通道名称（如“通道 1”）
        :param color: 标题颜色
        :return: QVBoxLayout 布局对象，同时将内部标签作为属性附加，方便更新
        """
        layout = QVBoxLayout()
        layout.setSpacing(4)

        # 标题标签（使用 heading 属性应用不同样式）
        title = QLabel(name)
        title.setProperty("heading", True)
        title.setStyleSheet(f"color: {color};")

        # 数据卡片（内含三个标签）
        frame = QFrame()
        frame.setObjectName("Card")
        inner = QVBoxLayout(frame)
        inner.setSpacing(2)

        v_label = QLabel("电压: 0.00 V")
        a_label = QLabel("电流: 0.00 A")
        p_label = QLabel("功率: 0.00 W")
        for lb in [v_label, a_label, p_label]:
            lb.setFont(QFont("Consolas", 11, QFont.Weight.Bold))  # 等宽字体加粗
            lb.setStyleSheet("color: #6750A4;")   # 强制使用正文色
            inner.addWidget(lb)

        layout.addWidget(title)
        layout.addWidget(frame)

        # 将标签引用附加到布局对象上，方便外部访问
        layout.v_label = v_label
        layout.a_label = a_label
        layout.p_label = p_label
        return layout

    def create_status_label(self, text, color):
        """创建底部状态标签，设置颜色和字体粗细"""
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color: {color}; font-weight: 600; font-size: 12px;")
        return lbl

    def refresh_ports(self):
        """刷新串口列表，填充到下拉框中"""
        self.port_combo.clear()
        ports = [p.device for p in serial.tools.list_ports.comports()]
        self.port_combo.addItems(ports if ports else ["无设备"])

    def update_data(self):
        """
        定时更新模拟数据：生成随机电压、电流，计算功率，更新显示标签和曲线，
        并随机改变供电模式、充电状态、温度状态，记录模式变化。
        """
        for i in range(3):
            # 生成随机电压（12~14V）和电流（0~5A）
            v = random.uniform(12, 14)
            a = random.uniform(0, 5)
            p = v * a
            # 更新对应通道的标签
            self.channels[i].v_label.setText(f"电压: {v:.2f} V")
            self.channels[i].a_label.setText(f"电流: {a:.2f} A")
            self.channels[i].p_label.setText(f"功率: {p:.2f} W")

            # 更新历史数据（左移一个单位，尾部添加新值）
            self.plot_history[i][:-1] = self.plot_history[i][1:]
            self.plot_history[i][-1] = p
            self.curves[i].setData(self.plot_history[i])  # 重绘曲线

        # ---------- 电池电量（随机0~100%） ----------
        battery = random.randint(0, 100)
        self.battery_label.setText(f"电池电量: {battery}%")

        # ---------- 供电模式（随机切换，变化时写入日志） ----------
        modes = ["储能电源模式", "变换电源模式"]
        curr_mode = random.choice(modes)
        if self.last_power_mode and self.last_power_mode != curr_mode:
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.log_area.append(f"[{ts}] {curr_mode}")
            self.log_area.moveCursor(QTextCursor.MoveOperation.End)  # 滚动到底部
        self.power_mode_label.setText(f"供电模式: {curr_mode}")
        self.last_power_mode = curr_mode

        # ---------- 充电状态（随机，并动态改变颜色） ----------
        charge_states = ["涓流充电", "恒流充电", "恒压充电", "不在充电"]
        charge_state = random.choice(charge_states)
        charge_colors = {
            "涓流充电": "#4A90E2",
            "恒流充电": "#0F7B6B",
            "恒压充电": "#FFB300",
            "不在充电": "#757575"
        }
        self.charge_mode_label.setText(f"充电状态: {charge_state}")
        self.charge_mode_label.setStyleSheet(
            f"color: {charge_colors[charge_state]}; font-weight: 600; font-size: 12px;"
        )

        # ---------- 温度状态（随机，动态改变颜色） ----------
        temp_states = ["NTC高温", "NTC中温", "NTC正常", "NTC低温"]
        temp_state = random.choice(temp_states)
        temp_colors = {
            "NTC高温": "#B3261E",
            "NTC中温": "#FF8A4C",
            "NTC正常": "#2E6D4C",
            "NTC低温": "#1565C0"
        }
        self.temp_label.setText(f"温度状态: {temp_state}")
        self.temp_label.setStyleSheet(
            f"color: {temp_colors[temp_state]}; font-weight: 600; font-size: 12px;"
        )

# 程序入口
if __name__ == "__main__":
    app = QApplication(sys.argv)      # 创建QApplication对象
    window = PowerMonitorApp()        # 创建主窗口
    window.show()                     # 显示窗口
    sys.exit(app.exec())              # 进入事件循环