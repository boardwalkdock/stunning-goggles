# 导入 pyserial 库，用于串口通信
import serial
# 导入 time 库，用于延时操作
import time

# 创建串口对象并配置参数
ser = serial.Serial(
    port='COM30',      # 串口端口号，Windows 系统使用 COM 口，Linux 可能为 /dev/ttyUSB0 等
    baudrate=9600,     # 波特率，与设备通信速率必须一致
    timeout=2          # 读取超时时间，单位为秒。如果 1 秒内没有数据，读取操作会返回
)

# 检查串口是否成功打开
if ser.is_open:
    # 如果打开成功，打印提示信息，ser.name 返回实际的端口名（如 'COM30'）
    print(f"已打开串口 {ser.name}")

# 使用 try...except...finally 结构处理异常，确保程序能正确关闭串口
try:
    print("开始每两秒发送数据，按 Ctrl+C 停止...")
    # 无限循环，持续发送和接收数据
    while True:
        # 发送指令 'UPS\r\n'，b 前缀表示字节串（bytes），因为串口通信需要字节数据
        # '\r\n' 是回车换行，通常作为 AT 指令的结束符
        ser.write(b'UPS\r\n')
        # 打印当前时间（格式：时:分:秒）和发送提示
        print(f"[{time.strftime('%H:%M:%S')}] 已发送指令")

        # 读取响应数据（非阻塞方式）
        # ser.in_waiting 返回输入缓冲区中等待读取的字节数
        while ser.in_waiting:
            # 读取一行数据，直到遇到换行符（\n）或超时
            # readline() 返回字节串，然后使用 decode() 解码为 UTF-8 字符串
            # errors='ignore' 忽略无法解码的字节，防止程序崩溃
            # strip() 去除字符串首尾的空白字符（如换行符、空格）
            response = ser.readline().decode('utf-8', errors='ignore').strip()
            # 如果响应内容非空，则打印出来
            if response:
                print("响应:", response)

        # 暂停 5 秒，然后继续循环（代码注释说改为2秒，但实际是5秒，根据需求可调整）
        time.sleep(1)  # 改为2秒

# 捕获键盘中断（Ctrl+C），实现优雅退出
except KeyboardInterrupt:
    print("\n用户中断，停止发送")
# 捕获串口相关的异常，例如端口被占用、设备断开等
except serial.SerialException as e:
    print("串口错误:", e)
# finally 块中的代码无论是否发生异常都会执行，用于清理资源
finally:
    # 关闭串口，释放资源
    ser.close()
    print("串口已关闭")