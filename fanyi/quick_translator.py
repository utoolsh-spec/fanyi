import customtkinter as ctk
import threading
import requests
import json
from pynput.keyboard import Listener, HotKey
import time
import os

# --- 配置 ---
CEREBRAS_API_KEY = "csk-wyen39hwckrdptne8nxr5myh54tv2dw54n26fx9pd9h99nj3"
HOTKEY = '<ctrl>+<shift>+f'
WINDOW_TITLE = "TurboAI翻译"

# 代理配置文件路径
CONFIG_FILE = "translator_config.json"

# 默认代理设置
DEFAULT_PROXY_HOST = "127.0.0.1"
DEFAULT_PROXY_PORT = 10809

# --- 日志函数 ---
def log(message):
    """带时间戳的日志输出"""
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}")


# --- 代理配置管理 ---
def load_proxy_config():
    """加载代理配置"""
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                config = json.load(f)
                return config.get('proxy_host', DEFAULT_PROXY_HOST), config.get('proxy_port', DEFAULT_PROXY_PORT)
    except Exception as e:
        log(f"加载代理配置失败: {e}")
    return DEFAULT_PROXY_HOST, DEFAULT_PROXY_PORT

def save_proxy_config(host, port):
    """保存代理配置"""
    try:
        config = {
            'proxy_host': host,
            'proxy_port': port
        }
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
        log(f"代理配置已保存: {host}:{port}")
        return True
    except Exception as e:
        log(f"保存代理配置失败: {e}")
        return False

# --- 核心翻译功能 ---
def translate_text(text_to_translate, target_language, model_name="qwen", proxy_host=None, proxy_port=None):
    """使用Cerebras API进行翻译，通过本地代理"""
    if not text_to_translate.strip():
        return ""
    
    # 使用传入的代理配置或默认配置
    if proxy_host is None or proxy_port is None:
        proxy_host, proxy_port = load_proxy_config()
    
    try:
        # 设置代理
        proxies = {
            'http': f'http://{proxy_host}:{proxy_port}',
            'https': f'http://{proxy_host}:{proxy_port}',
        }
        
        # 根据目标语言设置系统提示
        if target_language == "中文":
            system_prompt = "你是一个专业的翻译家，请将以下文本精准翻译成中文，只返回翻译结果，不要添加任何解释或对话。"
        else:
            system_prompt = "You are a professional translator. Please accurately translate the following text into English. Return only the translation result without any explanation or conversation."
        
        # 根据选择的模型使用不同的配置
        if model_name == "qwen":
            model = "qwen-3-coder-480b"
        else:  # gpt-oss-120b
            model = "gpt-oss-120b"
        
        # 构建请求数据
        data = {
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user", 
                    "content": text_to_translate
                }
            ],
            "model": model,
            "temperature": 0.3,
            "stream": False
        }
        
        # 设置请求头
        headers = {
            "accept": "application/json",
            "accept-language": "zh-CN,zh;q=0.9",
            "authorization": f"Bearer {CEREBRAS_API_KEY}",
            "content-type": "application/json",
            "priority": "u=1, i",
            "sec-ch-ua": "\"Not)A;Brand\";v=\"8\", \"Chromium\";v=\"138\", \"Google Chrome\";v=\"138\"",
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": "\"Windows\"",
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-site",
            "x-stainless-arch": "unknown",
            "x-stainless-lang": "js",
            "x-stainless-os": "Unknown",
            "x-stainless-package-version": "1.26.0",
            "x-stainless-retry-count": "0",
            "x-stainless-runtime": "browser:chrome",
            "x-stainless-runtime-version": "138.0.0",
            "x-stainless-timeout": "10000",
            "Referer": "https://cloud.cerebras.ai/"
        }
        
        # 发送请求
        response = requests.post(
            "https://api.cerebras.ai/v1/chat/completions",
            headers=headers,
            json=data,
            proxies=proxies,
            timeout=30
        )
        
        response.raise_for_status()
        result = response.json()
        
        # 提取翻译结果
        if "choices" in result and len(result["choices"]) > 0:
            return result["choices"][0]["message"]["content"]
        else:
            return "翻译结果格式错误"
            
    except Exception as e:
        print(f"翻译API调用失败: {e}")
        return f"翻译出错: {e}"

# --- GUI 界面部分 ---
class TranslatorApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(WINDOW_TITLE)
        self.geometry("800x400")
        
        # 获取屏幕尺寸并计算中心位置
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        window_width = 800
        window_height = 400
        
        # 计算中心位置
        center_x = int((screen_width - window_width) / 2)
        center_y = int((screen_height - window_height) / 2)
        
        # 设置窗口位置到屏幕中心
        self.geometry(f"{window_width}x{window_height}+{center_x}+{center_y}")
        self.attributes('-topmost', True) # 窗口置顶
        
        # 定义翻译方向
        self.translate_direction = "zh_to_en"  # zh_to_en: 中文到英文, en_to_zh: 英文到中文
        
        # 定义当前使用的模型
        self.current_model = "qwen"  # qwen 或 gpt-oss-120b
        
        # 加载代理配置
        self.proxy_host, self.proxy_port = load_proxy_config()

        # 配置网格布局 - 左右结构
        self.grid_columnconfigure(0, weight=1)  # 左框
        self.grid_columnconfigure(1, weight=0)  # 中间按钮
        self.grid_columnconfigure(2, weight=1)  # 右框
        self.grid_rowconfigure(0, weight=1)

        # 左输入框（带标签）
        self.left_frame = ctk.CTkFrame(self)
        self.left_frame.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        self.left_frame.grid_rowconfigure(1, weight=1)
        self.left_frame.grid_columnconfigure(0, weight=1)
        
        self.left_label = ctk.CTkLabel(self.left_frame, text="输入文本", font=("Arial", 12))
        self.left_label.grid(row=0, column=0, padx=5, pady=(5,0), sticky="w")
        
        self.left_textbox = ctk.CTkTextbox(self.left_frame, wrap="word", font=("Arial", 14))
        self.left_textbox.grid(row=1, column=0, padx=5, pady=5, sticky="nsew")
        self.left_textbox.bind("<Control-Return>", self.on_translate_triggered)
        
        # 中间控制区域
        self.control_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.control_frame.grid(row=0, column=1, padx=5, pady=10, sticky="ns")
        
        # 翻译方向切换按钮
        self.direction_button = ctk.CTkButton(
            self.control_frame, 
            text="中 → 英", 
            command=self.toggle_direction,
            width=80,
            height=40
        )
        self.direction_button.pack(pady=5)
        
        # 翻译按钮
        self.translate_button = ctk.CTkButton(
            self.control_frame, 
            text="翻译", 
            command=self.on_translate_triggered,
            width=80,
            height=40
        )
        self.translate_button.pack(pady=5)
        
        # 模型切换按钮
        self.model_button = ctk.CTkButton(
            self.control_frame, 
            text="Qwen", 
            command=self.toggle_model,
            width=80,
            height=40,
            fg_color="#4CAF50",  # 绿色表示当前选中
            hover_color="#45a049"
        )
        self.model_button.pack(pady=5)
        
        # 设置按钮
        self.settings_button = ctk.CTkButton(
            self.control_frame, 
            text="设置", 
            command=self.open_settings,
            width=80,
            height=40,
            fg_color="#9C27B0",  # 紫色表示设置
            hover_color="#7B1FA2"
        )
        self.settings_button.pack(pady=5)

        # 右结果框（带标签）
        self.right_frame = ctk.CTkFrame(self)
        self.right_frame.grid(row=0, column=2, padx=10, pady=10, sticky="nsew")
        self.right_frame.grid_rowconfigure(1, weight=1)
        self.right_frame.grid_columnconfigure(0, weight=1)
        
        self.right_label = ctk.CTkLabel(self.right_frame, text="翻译结果", font=("Arial", 12))
        self.right_label.grid(row=0, column=0, padx=5, pady=(5,0), sticky="w")
        
        self.right_textbox = ctk.CTkTextbox(self.right_frame, wrap="word", font=("Arial", 14), state="normal")
        self.right_textbox.grid(row=1, column=0, padx=5, pady=5, sticky="nsew")

        # 隐藏/显示 逻辑
        self.is_visible = False # 初始状态为不可见
        self.withdraw() # 启动时先隐藏窗口
        
        # 重写关闭按钮事件，改为隐藏窗口而不是退出
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def toggle_direction(self):
        """切换翻译方向"""
        if self.translate_direction == "zh_to_en":
            self.translate_direction = "en_to_zh"
            self.direction_button.configure(text="英 → 中")
            # 清空文本框内容
            self.left_textbox.delete("1.0", "end")
            self.right_textbox.delete("1.0", "end")
        else:
            self.translate_direction = "zh_to_en"
            self.direction_button.configure(text="中 → 英")
            # 清空文本框内容
            self.left_textbox.delete("1.0", "end")
            self.right_textbox.delete("1.0", "end")

    def toggle_model(self):
        """切换翻译模型"""
        if self.current_model == "qwen":
            self.current_model = "gpt"
            self.model_button.configure(
                text="GPT", 
                fg_color="#FF9800",  # 橙色表示GPT
                hover_color="#e68900"
            )
        else:
            self.current_model = "qwen"
            self.model_button.configure(
                text="Qwen", 
                fg_color="#4CAF50",  # 绿色表示Qwen
                hover_color="#45a049"
            )

    def on_translate_triggered(self, event=None):
        """当用户点击按钮或按快捷键时触发翻译"""
        # 输入始终在左边框
        input_text = self.left_textbox.get("1.0", "end-1c")
        
        # 根据翻译方向确定目标语言
        if self.translate_direction == "zh_to_en":
            target_language = "英文"
        else:
            target_language = "中文"
            
        if not input_text.strip():
            return
        
        # 禁用按钮，防止重复提交
        self.translate_button.configure(state="disabled", text="翻译中...")

        # 清空右边框并显示"翻译中..."
        self.right_textbox.delete("1.0", "end")
        self.right_textbox.insert("1.0", "正在翻译...")

        # 在新线程中运行翻译，避免UI卡死
        thread = threading.Thread(target=self.run_translation, args=(input_text, target_language, self.current_model, self.proxy_host, self.proxy_port))
        thread.daemon = True
        thread.start()

    def run_translation(self, text, target_language, model_name, proxy_host, proxy_port):
        """实际执行翻译并更新UI"""
        result = translate_text(text, target_language, model_name, proxy_host, proxy_port)
        # 通过 after 方法安全地在主线程中更新UI
        self.after(0, self.update_ui_with_result, result)

    def update_ui_with_result(self, result):
        """在主线程中更新UI"""
        # 翻译结果始终在右边框
        self.right_textbox.delete("1.0", "end")
        self.right_textbox.insert("1.0", result)

        # 恢复按钮
        self.translate_button.configure(state="normal", text="翻译")


    def on_close(self):
        """点击关闭按钮时隐藏窗口而不是退出程序"""
        self.withdraw()
        self.is_visible = False

    def toggle_window(self):
        """切换窗口的显示和隐藏状态"""
        if self.is_visible:
            self.withdraw()
            self.is_visible = False
        else:
            self.deiconify() # 显示窗口
            self.attributes('-topmost', True) # 确保在最前
            self.focus_force() # 获取焦点
            
            # 光标始终定位到左边输入框
            self.left_textbox.focus_set()
            self.is_visible = True

    def open_settings(self):
        """打开设置窗口"""
        settings_window = SettingsWindow(self)
        settings_window.grab_set()  # 模态窗口

    def update_proxy_config(self, host, port):
        """更新代理配置"""
        self.proxy_host = host
        self.proxy_port = port
        log(f"代理配置已更新: {host}:{port}")


class SettingsWindow(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.title("代理设置")
        self.geometry("300x200")
        
        # 窗口居中
        self.transient(parent)
        self.resizable(False, False)
        
        # 获取父窗口位置并居中
        x = parent.winfo_x() + (parent.winfo_width() - 300) // 2
        y = parent.winfo_y() + (parent.winfo_height() - 200) // 2
        self.geometry(f"+{x}+{y}")
        
        # 加载当前配置
        self.current_host, self.current_port = load_proxy_config()
        
        # 创建界面
        self.create_widgets()
        
    def create_widgets(self):
        """创建设置界面控件"""
        # 主框架
        main_frame = ctk.CTkFrame(self)
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        # 标题
        title_label = ctk.CTkLabel(main_frame, text="代理设置", font=("Arial", 16, "bold"))
        title_label.pack(pady=(0, 20))
        
        # 代理地址输入
        host_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        host_frame.pack(fill="x", pady=(0, 15))
        
        host_label = ctk.CTkLabel(host_frame, text="代理地址:", width=80)
        host_label.pack(side="left", padx=(0, 10))
        
        self.host_entry = ctk.CTkEntry(host_frame, placeholder_text="例如: 127.0.0.1")
        self.host_entry.pack(side="left", fill="x", expand=True)
        self.host_entry.insert(0, self.current_host)
        
        # 代理端口输入
        port_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        port_frame.pack(fill="x", pady=(0, 20))
        
        port_label = ctk.CTkLabel(port_frame, text="代理端口:", width=80)
        port_label.pack(side="left", padx=(0, 10))
        
        self.port_entry = ctk.CTkEntry(port_frame, placeholder_text="例如: 10809")
        self.port_entry.pack(side="left", fill="x", expand=True)
        self.port_entry.insert(0, str(self.current_port))
        
        # 按钮区域
        button_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        button_frame.pack(fill="x")
        
        # 保存按钮
        save_button = ctk.CTkButton(
            button_frame, 
            text="保存", 
            command=self.save_settings,
            fg_color="#4CAF50",
            hover_color="#45a049"
        )
        save_button.pack(side="right", padx=(10, 0))
        
        # 取消按钮
        cancel_button = ctk.CTkButton(
            button_frame, 
            text="取消", 
            command=self.destroy,
            fg_color="#f44336",
            hover_color="#da190b"
        )
        cancel_button.pack(side="right")
        
        # 默认按钮
        default_button = ctk.CTkButton(
            button_frame, 
            text="恢复默认", 
            command=self.set_default,
            fg_color="#FF9800",
            hover_color="#e68900"
        )
        default_button.pack(side="left")
        
    def save_settings(self):
        """保存设置"""
        host = self.host_entry.get().strip()
        port = self.port_entry.get().strip()
        
        # 验证输入
        if not host:
            self.show_error("代理地址不能为空！")
            return
            
        if not port.isdigit() or not (1 <= int(port) <= 65535):
            self.show_error("请输入有效的端口号（1-65535）！")
            return
            
        # 保存配置
        if save_proxy_config(host, int(port)):
            self.parent.update_proxy_config(host, int(port))
            self.destroy()
            log("代理设置已保存")
        else:
            self.show_error("保存配置失败！")
            
    def show_error(self, message):
        """显示错误信息"""
        error_window = ctk.CTkToplevel(self)
        error_window.title("错误")
        error_window.geometry("300x120")
        error_window.transient(self)
        error_window.resizable(False, False)
        
        # 居中显示
        x = self.winfo_x() + (self.winfo_width() - 300) // 2
        y = self.winfo_y() + (self.winfo_height() - 120) // 2
        error_window.geometry(f"+{x}+{y}")
        
        # 错误信息
        error_label = ctk.CTkLabel(error_window, text=message, font=("Arial", 12))
        error_label.pack(pady=30)
        
        # 确定按钮
        ok_button = ctk.CTkButton(
            error_window, 
            text="确定", 
            command=error_window.destroy,
            fg_color="#f44336",
            hover_color="#da190b"
        )
        ok_button.pack(pady=(0, 20))
            
    def set_default(self):
        """恢复默认设置"""
        self.host_entry.delete(0, "end")
        self.host_entry.insert(0, DEFAULT_PROXY_HOST)
        self.port_entry.delete(0, "end")
        self.port_entry.insert(0, str(DEFAULT_PROXY_PORT))


# --- 全局热键监听部分 (这是修改的重点) ---
def setup_hotkey_listener(app):
    """带有详细日志的热键监听器"""
    log("开始设置热键监听器...")

    def on_activate():
        #log(f"热键 {HOTKEY} 已被激活！") # <-- 添加日志
        app.after(0, app.toggle_window)

    def for_canonical(f):
        # 这是一个帮助函数，用于确保我们处理的是按键的规范形式
        return lambda k: f(listener.canonical(k))

    # 定义一个通用的按键按下事件，用于调试
    def on_press(key):
        #log(f"按键按下: {key}") # <-- 核心调试日志：打印所有按键事件
        # 调用热键处理函数
        hotkey.press(listener.canonical(key))

    # 定义一个通用的按键释放事件，用于调试
    def on_release(key):
        # log(f"按键释放: {key}") # 释放日志通常太多，可以先注释掉
        hotkey.release(listener.canonical(key))

    try:
        hotkey_combination = HotKey.parse(HOTKEY)
        #log(f"成功解析热键: {hotkey_combination}")
    except Exception as e:
        #log(f"错误：无法解析热键字符串 '{HOTKEY}'. 错误信息: {e}")
        return

    hotkey = HotKey(hotkey_combination, on_activate)
    
    listener = Listener(on_press=on_press, on_release=on_release)
    listener.daemon = True
    listener.start()
    
    log("热键监听器已在后台线程启动。")
    log(f"请尝试按下 {HOTKEY} 来激活窗口。")
    log("--- 等待按键输入 ---")


if __name__ == "__main__":
    ctk.set_appearance_mode("system")
    ctk.set_default_color_theme("blue")

    log("应用程序启动...")
    app = TranslatorApp()
    
    setup_hotkey_listener(app)

    app.mainloop()
    log("应用程序已退出。")

