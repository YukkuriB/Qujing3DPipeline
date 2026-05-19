# -*- coding: utf-8 -*-
"""
Mask Map Generator Tool
基于贴图通道融合的 Mask Map 生成工具
功能：
- 工作目录选择和贴图自动加载
- 通道映射配置（R-Metallic, G-AO, B-Height, A-Smoothness）
- 融合导出为 PNG 格式的 Mask Map
- 支持8位、16位、32位PNG自动检测和处理
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
from PIL import Image, ImageTk
import os
import json
from datetime import datetime
import numpy as np

# 尝试导入imageio用于更好的16位支持
try:
    import imageio.v3 as iio
    HAS_IMAGEIO = True
except ImportError:
    try:
        import imageio as iio
        HAS_IMAGEIO = True
    except ImportError:
        HAS_IMAGEIO = False


class MaskMapGeneratorApp:
    """Mask Map 生成器应用"""

    def __init__(self, root):
        self.root = root
        self.root.title("曲径 - 贴图优化")
        self.root.geometry("1400x867")  # 高度+67px适应header

        # 设置窗口图标
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Assets", "QujingIcon.png")
        if os.path.exists(icon_path):
            icon_image = Image.open(icon_path)
            icon_photo = ImageTk.PhotoImage(icon_image)
            self.root.iconphoto(True, icon_photo)
            self._icon_photo = icon_photo  # 保持引用防止垃圾回收

        # 配置文件
        self.config_file = "maskmap_generator_config.json"

        # 工作目录
        self.current_workdir = None

        # 检查器数据
        self.last_inspected_file = None
        self.last_inspected_channels = {}

        # 贴图数据
        self.texture_files = []  # 所有找到的贴图文件列表
        self.loaded_textures = {}  # 已加载的贴图 {filename: PIL.Image}

        # 通道映射配置
        self.channel_mapping = {
            "R": None,  # Metallic
            "G": None,  # Ambient Occlusion
            "B": None,  # Height
            "A": None   # Smoothness
        }

        # Roughness转Smoothness模式
        self.roughness_to_smoothness = tk.BooleanVar(value=False)

        # 加载配置
        self.load_config()

        # 创建界面
        self.setup_ui()

        # 设置窗口关闭时保存配置
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def setup_ui(self):
        """创建用户界面"""
        # Header栏 - 67px高，白底，贯通左右
        header_frame = tk.Frame(self.root, height=67, bg='white')
        header_frame.pack(fill=tk.X, side=tk.TOP)
        header_frame.pack_propagate(False)

        # 左侧：职能文字标签
        func_label = tk.Label(header_frame, text="贴图优化",
                              font=("Microsoft YaHei", 24, "bold"),
                              fg='#333333', bg='white')
        func_label.pack(side=tk.LEFT, padx=15, pady=15)

        # 右侧：header图片
        header_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Assets", "QuJingHeader.png")
        if os.path.exists(header_path):
            header_img = Image.open(header_path)
            # 缩小到原来的3/4
            new_width = int(header_img.width * 0.75)
            new_height = int(header_img.height * 0.75)
            header_img = header_img.resize((new_width, new_height), Image.LANCZOS)
            header_photo = ImageTk.PhotoImage(header_img)
            header_label = tk.Label(header_frame, image=header_photo, bg='white')
            header_label.image = header_photo  # 保持引用
            header_label.pack(side=tk.RIGHT)

        # 主容器
        main_container = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 左侧面板：工作目录和贴图列表
        left_panel = ttk.Frame(main_container)
        main_container.add(left_panel, weight=1)

        # 中间面板：通道映射配置
        middle_panel = ttk.Frame(main_container)
        main_container.add(middle_panel, weight=1)

        # 右侧面板：预览和日志
        right_panel = ttk.Frame(main_container)
        main_container.add(right_panel, weight=1)

        # ========== 左侧面板 ==========
        self.setup_workdir_section(left_panel)
        self.setup_texture_list_section(left_panel)

        # ========== 中间面板 ==========
        self.setup_channel_mapping_section(middle_panel)
        self.setup_inspector_section(middle_panel)

        # ========== 右侧面板 ==========
        self.setup_preview_section(right_panel)
        self.setup_log_section(right_panel)

    def setup_workdir_section(self, parent):
        """工作目录配置区"""
        workdir_frame = ttk.LabelFrame(parent, text="工作目录", padding=10)
        workdir_frame.pack(fill=tk.X, padx=5, pady=5)

        # 工作目录输入
        ttk.Label(workdir_frame, text="目录:").grid(row=0, column=0, sticky=tk.W, pady=5)

        self.workdir_entry = ttk.Entry(workdir_frame, width=30)
        self.workdir_entry.grid(row=0, column=1, sticky=tk.EW, padx=5)
        if self.current_workdir:
            self.workdir_entry.insert(0, self.current_workdir)

        # 按钮组
        btn_frame = ttk.Frame(workdir_frame)
        btn_frame.grid(row=0, column=2, padx=5)

        ttk.Button(btn_frame, text="浏览", command=self.browse_workdir, width=6).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="加载", command=self.load_workdir, width=6).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="清除", command=self.clear_workdir, width=6).pack(side=tk.LEFT, padx=2)

        # 状态标签
        status_text = "状态: 未设置" if not self.current_workdir else "状态: " + str(self.current_workdir)
        self.workdir_status_label = ttk.Label(
            workdir_frame,
            text=status_text,
            foreground="gray" if not self.current_workdir else "green",
            wraplength=300
        )
        self.workdir_status_label.grid(row=1, column=0, columnspan=3, sticky=tk.W, pady=5)

        workdir_frame.columnconfigure(1, weight=1)

    def setup_texture_list_section(self, parent):
        """贴图列表区"""
        list_frame = ttk.LabelFrame(parent, text="贴图列表", padding=10)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 搜索过滤
        search_frame = ttk.Frame(list_frame)
        search_frame.pack(fill=tk.X, pady=(0, 5))

        ttk.Label(search_frame, text="搜索:").pack(side=tk.LEFT, padx=(0, 5))
        self.search_var = tk.StringVar()
        self.search_var.trace('w', lambda *args: self.filter_texture_list())
        ttk.Entry(search_frame, textvariable=self.search_var).pack(side=tk.LEFT, fill=tk.X, expand=True)

        # 列表框架
        list_container = ttk.Frame(list_frame)
        list_container.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(list_container)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.texture_listbox = tk.Listbox(
            list_container,
            yscrollcommand=scrollbar.set,
            font=("Courier", 9),
            selectmode=tk.SINGLE
        )
        self.texture_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.texture_listbox.yview)

        # 双击预览
        self.texture_listbox.bind('<Double-Button-1>', self.on_texture_double_click)

    def setup_channel_mapping_section(self, parent):
        """通道映射配置区"""
        mapping_frame = ttk.LabelFrame(parent, text="通道映射配置", padding=10)
        mapping_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 说明文本
        info_lines = [
            "Mask Map 通道说明:",
            "R (红色) - Metallic 金属度",
            "G (绿色) - Ambient Occlusion 环境光遮蔽",
            "B (蓝色) - Height 高度图",
            "A (透明) - Smoothness 光滑度",
            "",
            "选择贴图文件并分配到对应通道"
        ]
        info_text = "\n".join(info_lines)

        info_label = ttk.Label(
            mapping_frame,
            text=info_text,
            justify=tk.LEFT,
            foreground="gray",
            font=("Arial", 8)
        )
        info_label.pack(fill=tk.X, pady=(0, 10))

        # 通道映射控件
        channels = [
            ("R", "Metallic (金属度)", "red"),
            ("G", "Ambient Occlusion (AO)", "green"),
            ("B", "Height (高度)", "blue"),
            ("A", "Smoothness (光滑度)", "gray")
        ]

        self.channel_vars = {}
        self.channel_labels = {}

        for channel_id, channel_name, color in channels:
            frame = ttk.LabelFrame(mapping_frame, text="{} - {}".format(channel_id, channel_name), padding=5)
            frame.pack(fill=tk.X, pady=5)

            # 当前选择显示
            label = ttk.Label(frame, text="未选择", foreground="gray", wraplength=300)
            label.pack(fill=tk.X, pady=2)
            self.channel_labels[channel_id] = label

            # 按钮组
            btn_frame = ttk.Frame(frame)
            btn_frame.pack(fill=tk.X, pady=2)

            ttk.Button(
                btn_frame,
                text="从列表选择",
                command=lambda ch=channel_id: self.assign_from_list(ch)
            ).pack(side=tk.LEFT, padx=2)

            ttk.Button(
                btn_frame,
                text="浏览文件",
                command=lambda ch=channel_id: self.assign_from_file(ch)
            ).pack(side=tk.LEFT, padx=2)

            ttk.Button(
                btn_frame,
                text="清除",
                command=lambda ch=channel_id: self.clear_channel(ch)
            ).pack(side=tk.LEFT, padx=2)

        # Roughness转Smoothness选项
        roughness_frame = ttk.Frame(mapping_frame)
        roughness_frame.pack(fill=tk.X, pady=10)

        ttk.Checkbutton(
            roughness_frame,
            text="A通道使用Roughness转Smoothness模式 (勾选后A通道贴图将被视为Roughness并反转)",
            variable=self.roughness_to_smoothness
        ).pack(anchor=tk.W)

        # 导出按钮
        export_frame = ttk.Frame(mapping_frame)
        export_frame.pack(fill=tk.X, pady=20)

        self.export_btn = ttk.Button(
            export_frame,
            text="生成 Mask Map",
            command=self.generate_mask_map,
            state=tk.DISABLED
        )
        self.export_btn.pack(fill=tk.X, padx=5)

    def setup_inspector_section(self, parent):
        """Mask Map 检查器区"""
        inspector_frame = ttk.LabelFrame(parent, text="Mask Map 检查器", padding=10)
        inspector_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 说明
        info_text = "选择一张 Mask Map 贴图，查看其 RGBA 四个通道的分解预览"
        ttk.Label(
            inspector_frame,
            text=info_text,
            foreground="gray",
            font=("Arial", 8),
            wraplength=250
        ).pack(fill=tk.X, pady=(0, 10))

        # 手动指定位深度
        self.inspector_force_16bit = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            inspector_frame,
            text="强制按16位读取",
            variable=self.inspector_force_16bit
        ).pack(anchor=tk.W, pady=(0, 5))

        # 文件选择
        file_frame = ttk.Frame(inspector_frame)
        file_frame.pack(fill=tk.X, pady=5)

        ttk.Button(
            file_frame,
            text="从列表选择",
            command=self.inspect_from_list
        ).pack(fill=tk.X)

        ttk.Button(
            file_frame,
            text="导出分离通道",
            command=self.export_separated_channels
        ).pack(fill=tk.X, pady=(5, 0))

        # 当前检查的文件
        self.inspector_label = ttk.Label(
            inspector_frame,
            text="未选择文件",
            foreground="gray",
            wraplength=250
        )
        self.inspector_label.pack(fill=tk.X, pady=10)

        # 通道预览网格
        preview_grid = ttk.Frame(inspector_frame)
        preview_grid.pack(fill=tk.BOTH, expand=True, pady=5)

        # 创建四个通道预览画布
        self.channel_canvases = {}
        self.channel_images = {}

        channels = [
            ("R", "Metallic", 0, 0),
            ("G", "AO", 0, 1),
            ("B", "Height", 1, 0),
            ("A", "Smoothness", 1, 1)
        ]

        for channel_id, channel_name, row, col in channels:
            frame = ttk.LabelFrame(preview_grid, text="{} - {}".format(channel_id, channel_name), padding=3)
            frame.grid(row=row, column=col, padx=3, pady=3, sticky="nsew")

            canvas = tk.Canvas(frame, bg="gray20", width=120, height=120)
            canvas.pack(fill=tk.BOTH, expand=True)

            self.channel_canvases[channel_id] = canvas
            self.channel_images[channel_id] = None

        preview_grid.columnconfigure(0, weight=1)
        preview_grid.columnconfigure(1, weight=1)
        preview_grid.rowconfigure(0, weight=1)
        preview_grid.rowconfigure(1, weight=1)

    def setup_preview_section(self, parent):
        """预览区"""
        preview_frame = ttk.LabelFrame(parent, text="预览", padding=10)
        preview_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 预览画布
        self.preview_canvas = tk.Canvas(preview_frame, bg="gray20", height=300)
        self.preview_canvas.pack(fill=tk.BOTH, expand=True)

        # 预览说明
        preview_text = "双击贴图列表中的文件可预览\n生成后会显示 Mask Map 预览"
        self.preview_label = ttk.Label(
            preview_frame,
            text=preview_text,
            foreground="gray"
        )
        self.preview_label.pack(pady=5)

        self.preview_image = None  # 保持图片引用

    def setup_log_section(self, parent):
        """日志区"""
        log_frame = ttk.LabelFrame(parent, text="操作日志", padding=10)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.log_text = scrolledtext.ScrolledText(log_frame, height=10, wrap=tk.WORD, font=("Courier", 8))
        self.log_text.pack(fill=tk.BOTH, expand=True)

    # ========== 配置管理 ==========
    def load_config(self):
        """加载配置文件"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.current_workdir = config.get("workdir", None)
            except Exception as e:
                print("加载配置失败: {}".format(e))

    def save_config(self):
        """保存配置到文件"""
        try:
            config = {
                "workdir": self.current_workdir
            }
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print("保存配置失败: {}".format(e))

    def on_closing(self):
        """窗口关闭时"""
        self.save_config()
        self.root.destroy()

    def log_message(self, message):
        """添加日志信息"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_entry = "[{}] {}\n".format(timestamp, message)
        self.log_text.insert(tk.END, log_entry)
        self.log_text.see(tk.END)

    def detect_bit_depth(self, img):
        """检测图像位深度"""
        # PIL的info属性可能包含位深度信息
        if 'bits' in img.info:
            bits_per_sample = img.info['bits']
            if isinstance(bits_per_sample, (list, tuple)):
                bit_depth = max(bits_per_sample)
            else:
                bit_depth = bits_per_sample

            # 转换为numpy数组验证实际数据类型
            img_array = np.array(img)
            dtype = img_array.dtype

            return bit_depth, dtype

        # 如果没有bits信息，从模式和数据类型推断
        mode = img.mode
        img_array = np.array(img)
        dtype = img_array.dtype

        # 根据dtype判断位深度
        if dtype == np.uint8:
            bit_depth = 8
        elif dtype == np.uint16:
            bit_depth = 16
        elif dtype == np.float32 or dtype == np.float64:
            bit_depth = 32
        elif mode == 'I' or mode.startswith('I;'):
            # I模式是32位整数，但可能用于存储16位数据
            bit_depth = 16
        else:
            # 默认按8位处理
            bit_depth = 8

        return bit_depth, dtype

    def _convert_bit_depth(self, data, from_depth, to_depth):
        """转换数据的位深度"""
        if from_depth == to_depth:
            # 位深度相同，直接返回
            if to_depth == 8:
                return data.astype(np.uint8)
            elif to_depth == 16:
                return data.astype(np.uint16)
            else:
                return data.astype(np.float32)

        # 定义各位深度的最大值
        max_values = {8: 255, 16: 65535, 32: 1.0}

        # 归一化到0-1
        if from_depth == 32:
            normalized = data.astype(np.float32)
        else:
            normalized = data.astype(np.float32) / max_values[from_depth]

        # 转换到目标位深度
        if to_depth == 8:
            return (normalized * max_values[8]).astype(np.uint8)
        elif to_depth == 16:
            return (normalized * max_values[16]).astype(np.uint16)
        else:  # 32
            return normalized.astype(np.float32)

    # ========== 工作目录操作 ==========
    def browse_workdir(self):
        """浏览选择工作目录"""
        directory = filedialog.askdirectory(title="选择工作目录")
        if directory:
            self.workdir_entry.delete(0, tk.END)
            self.workdir_entry.insert(0, directory)

    def load_workdir(self):
        """加载工作目录"""
        workdir = self.workdir_entry.get().strip()

        if not workdir:
            messagebox.showwarning("警告", "请输入或选择工作目录")
            return

        if not os.path.exists(workdir):
            messagebox.showerror("错误", "目录不存在")
            return

        self.current_workdir = workdir
        self.workdir_status_label.config(text="状态: " + workdir, foreground="green")
        self.log_message("已设置工作目录: {}".format(workdir))

        # 扫描贴图文件
        self.scan_textures()
        self.save_config()

    def clear_workdir(self):
        """清除工作目录"""
        self.current_workdir = None
        self.workdir_entry.delete(0, tk.END)
        self.workdir_status_label.config(text="状态: 未设置", foreground="gray")
        self.texture_files.clear()
        self.loaded_textures.clear()
        self.texture_listbox.delete(0, tk.END)
        self.log_message("已清除工作目录")
        self.save_config()

    def scan_textures(self):
        """扫描工作目录中的贴图文件"""
        if not self.current_workdir:
            return

        self.texture_files.clear()
        self.texture_listbox.delete(0, tk.END)

        supported_formats = ('.png', '.jpg', '.jpeg', '.tga', '.bmp', '.tif', '.tiff')

        try:
            for file in os.listdir(self.current_workdir):
                if file.lower().endswith(supported_formats):
                    self.texture_files.append(file)

            # 排序
            self.texture_files.sort()

            # 显示到列表
            for file in self.texture_files:
                self.texture_listbox.insert(tk.END, file)

            self.log_message("找到 {} 个贴图文件".format(len(self.texture_files)))

        except Exception as e:
            messagebox.showerror("错误", "扫描贴图失败:\n{}".format(str(e)))
            self.log_message("错误: 扫描贴图失败 - {}".format(str(e)))

    def filter_texture_list(self):
        """根据搜索词过滤贴图列表"""
        search_term = self.search_var.get().lower()

        self.texture_listbox.delete(0, tk.END)

        for file in self.texture_files:
            if search_term in file.lower():
                self.texture_listbox.insert(tk.END, file)

    # ========== 通道映射操作 ==========
    def assign_from_list(self, channel):
        """从列表选择贴图分配到通道"""
        selected_indices = self.texture_listbox.curselection()
        if not selected_indices:
            messagebox.showinfo("提示", "请先在贴图列表中选择一个文件")
            return

        selected_file = self.texture_listbox.get(selected_indices[0])
        self.assign_texture_to_channel(channel, selected_file)

    def assign_from_file(self, channel):
        """浏览文件分配到通道"""
        file_path = filedialog.askopenfilename(
            title="选择 {} 通道贴图".format(channel),
            filetypes=[
                ("图像文件", "*.png *.jpg *.jpeg *.tga *.bmp *.tif *.tiff"),
                ("所有文件", "*.*")
            ]
        )

        if not file_path:
            return

        self.assign_texture_to_channel(channel, file_path, is_full_path=True)

    def load_image_with_bitdepth(self, file_path):
        """加载图像并保持原始位深度"""
        # 首先尝试使用imageio（更可靠地处理16位）
        if HAS_IMAGEIO:
            try:
                img_array = iio.imread(file_path)

                # 检测数据类型
                dtype = img_array.dtype
                if dtype == np.uint8:
                    bit_depth = 8
                elif dtype == np.uint16:
                    bit_depth = 16
                elif dtype in (np.float32, np.float64):
                    bit_depth = 32
                else:
                    bit_depth = 8

                # 转换为PIL Image以便后续处理
                if len(img_array.shape) == 2:
                    # 灰度图
                    if dtype == np.uint8:
                        img = Image.fromarray(img_array, mode='L')
                    elif dtype == np.uint16:
                        img = Image.fromarray(img_array, mode='I;16')
                    else:
                        img = Image.fromarray(img_array.astype(np.float32), mode='F')
                elif len(img_array.shape) == 3:
                    # 彩色图，需要转换为灰度
                    if img_array.shape[2] >= 3:
                        # RGB或RGBA
                        gray = np.dot(img_array[...,:3], [0.299, 0.587, 0.114])
                        if dtype == np.uint8:
                            img = Image.fromarray(gray.astype(np.uint8), mode='L')
                        elif dtype == np.uint16:
                            img = Image.fromarray(gray.astype(np.uint16), mode='I;16')
                        else:
                            img = Image.fromarray(gray.astype(np.float32), mode='F')
                    else:
                        # 单通道
                        img = Image.fromarray(img_array[:,:,0], mode='L')

                return img, bit_depth, dtype

            except Exception as e:
                self.log_message("imageio加载失败，回退到PIL: {}".format(str(e)))

        # 回退到PIL
        img = Image.open(file_path)
        bit_depth, dtype = self.detect_bit_depth(img)
        return img, bit_depth, dtype

    def assign_texture_to_channel(self, channel, texture, is_full_path=False):
        """分配贴图到通道"""
        if is_full_path:
            texture_path = texture
            texture_name = os.path.basename(texture)
        else:
            texture_path = os.path.join(self.current_workdir, texture)
            texture_name = texture

        # 验证文件存在
        if not os.path.exists(texture_path):
            messagebox.showerror("错误", "文件不存在:\n{}".format(texture_path))
            return

        # 尝试加载图片
        try:
            # 使用新的加载函数，保持位深度
            img, bit_depth, dtype = self.load_image_with_bitdepth(texture_path)

            # 转换为灰度图但保持位深度
            if img.mode in ('RGB', 'RGBA', 'P'):
                # 先转换为RGB再取亮度
                if img.mode == 'P':
                    img = img.convert('RGB')

                # 根据位深度选择转换方法
                if bit_depth == 8:
                    img = img.convert('L')
                else:
                    # 对于高位深度，手动提取亮度
                    img_array = np.array(img)
                    if len(img_array.shape) == 3 and img_array.shape[2] >= 3:
                        # 计算灰度 (0.299*R + 0.587*G + 0.114*B)
                        gray = np.dot(img_array[...,:3], [0.299, 0.587, 0.114])
                    else:
                        gray = img_array

                    # 保持原始数据类型
                    if bit_depth == 16:
                        gray = gray.astype(np.uint16)
                        img = Image.fromarray(gray, mode='I;16')
                    elif bit_depth == 32:
                        gray = gray.astype(np.float32)
                        img = Image.fromarray(gray, mode='F')
                    else:
                        gray = gray.astype(np.uint8)
                        img = Image.fromarray(gray, mode='L')
            elif img.mode == 'L':
                # 已经是8位灰度图
                pass
            elif img.mode in ('I', 'I;16', 'F'):
                # 已经是高位深度灰度图
                pass
            else:
                # 其他模式，尝试转换
                if bit_depth == 8:
                    img = img.convert('L')
                else:
                    img_array = np.array(img)
                    if bit_depth == 16:
                        img = Image.fromarray(img_array.astype(np.uint16), mode='I;16')
                    else:
                        img = Image.fromarray(img_array.astype(np.float32), mode='F')

            # 保存到映射
            self.channel_mapping[channel] = {
                "path": texture_path,
                "name": texture_name,
                "image": img,
                "bit_depth": bit_depth,
                "dtype": dtype
            }

            # 更新UI - 显示文件名和位深度
            display_text = "{}\n({} 位)".format(texture_name, bit_depth)
            self.channel_labels[channel].config(text=display_text, foreground="green")
            self.log_message("已分配 {} 通道: {} ({} 位, {})".format(
                channel, texture_name, bit_depth, dtype
            ))

            # 检查是否可以生成
            self.check_can_generate()

        except Exception as e:
            messagebox.showerror("错误", "加载贴图失败:\n{}".format(str(e)))
            self.log_message("错误: 加载贴图失败 - {}".format(str(e)))

    def clear_channel(self, channel):
        """清除通道分配"""
        self.channel_mapping[channel] = None
        self.channel_labels[channel].config(text="未选择", foreground="gray")
        self.log_message("已清除 {} 通道".format(channel))
        self.check_can_generate()

    def check_can_generate(self):
        """检查是否可以生成 Mask Map"""
        # 至少需要一个通道有贴图
        has_any = any(v is not None for v in self.channel_mapping.values())

        if has_any:
            self.export_btn.config(state=tk.NORMAL)
        else:
            self.export_btn.config(state=tk.DISABLED)

    # ========== 预览操作 ==========
    def on_texture_double_click(self, event):
        """双击贴图列表项预览"""
        selected_indices = self.texture_listbox.curselection()
        if not selected_indices:
            return

        selected_file = self.texture_listbox.get(selected_indices[0])
        texture_path = os.path.join(self.current_workdir, selected_file)

        self.preview_texture(texture_path, selected_file)

    def preview_texture(self, texture_path, texture_name):
        """预览贴图"""
        try:
            img = Image.open(texture_path)

            # 缩放到预览大小
            canvas_width = self.preview_canvas.winfo_width()
            canvas_height = self.preview_canvas.winfo_height()

            # 如果canvas还没初始化大小，使用默认值
            if canvas_width <= 1:
                canvas_width = 400
            if canvas_height <= 1:
                canvas_height = 300

            img.thumbnail((canvas_width - 20, canvas_height - 20), Image.Resampling.LANCZOS)

            # 转换为PhotoImage
            photo = ImageTk.PhotoImage(img)

            # 显示到画布
            self.preview_canvas.delete("all")
            x = canvas_width // 2
            y = canvas_height // 2
            self.preview_canvas.create_image(x, y, image=photo)

            # 保持引用
            self.preview_image = photo

            # 更新说明
            preview_info = "预览: {}\n尺寸: {}x{}".format(texture_name, img.size[0], img.size[1])
            self.preview_label.config(text=preview_info)

        except Exception as e:
            messagebox.showerror("错误", "预览失败:\n{}".format(str(e)))
            self.log_message("错误: 预览失败 - {}".format(str(e)))

    # ========== Mask Map 生成 ==========
    def generate_mask_map(self):
        """生成 Mask Map"""
        # 检查是否有通道
        channels_assigned = [ch for ch, data in self.channel_mapping.items() if data is not None]

        if not channels_assigned:
            messagebox.showwarning("警告", "请至少分配一个通道")
            return

        self.log_message("=== 开始生成 Mask Map ===")
        self.log_message("已分配通道: {}".format(", ".join(channels_assigned)))

        try:
            # 获取所有已分配图片的尺寸和位深度
            sizes = [data["image"].size for data in self.channel_mapping.values() if data is not None]
            bit_depths = [data["bit_depth"] for data in self.channel_mapping.values() if data is not None]

            # 检查尺寸是否一致
            if len(set(sizes)) > 1:
                result = messagebox.askyesno(
                    "尺寸不一致",
                    "贴图尺寸不一致:\n{}\n\n是否继续？（将统一调整到第一张贴图的尺寸）".format(sizes)
                )
                if not result:
                    return

            # 使用第一个通道的尺寸作为目标尺寸
            target_size = sizes[0]
            width, height = target_size

            # 获取所有通道的位深度信息
            max_bit_depth = max(bit_depths)
            self.log_message("目标尺寸: {}x{}".format(width, height))
            self.log_message("输入通道位深度: {}".format(bit_depths))
            self.log_message("检测到最高位深度: {} 位".format(max_bit_depth))

            # 弹出对话框让用户选择输出位深度
            bit_depth_dialog = tk.Toplevel(self.root)
            bit_depth_dialog.title("选择输出位深度")
            bit_depth_dialog.geometry("350x200")
            bit_depth_dialog.transient(self.root)
            bit_depth_dialog.grab_set()

            ttk.Label(
                bit_depth_dialog,
                text="请选择输出 Mask Map 的位深度:",
                font=("Arial", 11, "bold")
            ).pack(pady=20)

            ttk.Label(
                bit_depth_dialog,
                text="检测到输入最高位深度: {} 位".format(max_bit_depth),
                foreground="gray"
            ).pack(pady=5)

            selected_bit_depth = tk.IntVar(value=max_bit_depth if max_bit_depth in [8, 16] else 8)

            radio_frame = ttk.Frame(bit_depth_dialog)
            radio_frame.pack(pady=10)

            ttk.Radiobutton(
                radio_frame,
                text="8 位 (标准)",
                variable=selected_bit_depth,
                value=8
            ).pack(anchor=tk.W, pady=3)

            ttk.Radiobutton(
                radio_frame,
                text="16 位 (高精度)",
                variable=selected_bit_depth,
                value=16
            ).pack(anchor=tk.W, pady=3)

            user_confirmed = tk.BooleanVar(value=False)

            def on_confirm():
                user_confirmed.set(True)
                bit_depth_dialog.destroy()

            def on_cancel():
                bit_depth_dialog.destroy()

            btn_frame = ttk.Frame(bit_depth_dialog)
            btn_frame.pack(pady=15)

            ttk.Button(btn_frame, text="确定", command=on_confirm, width=12).pack(side=tk.LEFT, padx=5)
            ttk.Button(btn_frame, text="取消", command=on_cancel, width=12).pack(side=tk.LEFT, padx=5)

            self.root.wait_window(bit_depth_dialog)

            if not user_confirmed.get():
                self.log_message("用户取消生成")
                return

            output_bit_depth = selected_bit_depth.get()
            self.log_message("用户选择输出位深度: {} 位".format(output_bit_depth))

            # 根据位深度选择数据类型
            if output_bit_depth == 8:
                dtype = np.uint8
                max_value = 255
            elif output_bit_depth == 16:
                dtype = np.uint16
                max_value = 65535
            else:  # 32位
                dtype = np.float32
                max_value = 1.0

            # 准备通道数据
            r_data = np.zeros((height, width), dtype=dtype)
            g_data = np.zeros((height, width), dtype=dtype)
            b_data = np.zeros((height, width), dtype=dtype)
            a_data = np.full((height, width), max_value, dtype=dtype)  # 默认不透明

            # 填充各通道数据
            if self.channel_mapping["R"] is not None:
                img = self.channel_mapping["R"]["image"]
                if img.size != target_size:
                    img = img.resize(target_size, Image.Resampling.LANCZOS)
                channel_data = np.array(img)
                # 转换到目标位深度
                r_data = self._convert_bit_depth(channel_data, self.channel_mapping["R"]["bit_depth"], output_bit_depth)
                self.log_message("✓ R通道 (Metallic) 已填充")

            if self.channel_mapping["G"] is not None:
                img = self.channel_mapping["G"]["image"]
                if img.size != target_size:
                    img = img.resize(target_size, Image.Resampling.LANCZOS)
                channel_data = np.array(img)
                g_data = self._convert_bit_depth(channel_data, self.channel_mapping["G"]["bit_depth"], output_bit_depth)
                self.log_message("✓ G通道 (AO) 已填充")

            if self.channel_mapping["B"] is not None:
                img = self.channel_mapping["B"]["image"]
                if img.size != target_size:
                    img = img.resize(target_size, Image.Resampling.LANCZOS)
                channel_data = np.array(img)
                b_data = self._convert_bit_depth(channel_data, self.channel_mapping["B"]["bit_depth"], output_bit_depth)
                self.log_message("✓ B通道 (Height) 已填充")

            if self.channel_mapping["A"] is not None:
                img = self.channel_mapping["A"]["image"]
                if img.size != target_size:
                    img = img.resize(target_size, Image.Resampling.LANCZOS)
                channel_data = np.array(img)
                a_data = self._convert_bit_depth(channel_data, self.channel_mapping["A"]["bit_depth"], output_bit_depth)

                # 如果启用了Roughness转Smoothness模式，则反转数值
                if self.roughness_to_smoothness.get():
                    a_data = max_value - a_data
                    self.log_message("✓ A通道 (Roughness->Smoothness) 已填充并反转")
                else:
                    self.log_message("✓ A通道 (Smoothness) 已填充")

            # 合并通道 - 确保数据类型一致
            if output_bit_depth == 8:
                r_data = r_data.astype(np.uint8)
                g_data = g_data.astype(np.uint8)
                b_data = b_data.astype(np.uint8)
                a_data = a_data.astype(np.uint8)
            elif output_bit_depth == 16:
                r_data = r_data.astype(np.uint16)
                g_data = g_data.astype(np.uint16)
                b_data = b_data.astype(np.uint16)
                a_data = a_data.astype(np.uint16)

            rgba_data = np.stack([r_data, g_data, b_data, a_data], axis=-1)

            # 根据位深度创建图像
            if output_bit_depth == 8:
                mask_map = Image.fromarray(rgba_data, 'RGBA')
            elif output_bit_depth == 16:
                # PIL不能直接创建16位RGBA图像
                # 我们需要先转换为8位用于预览，但保留16位数据用于保存
                rgba_8bit_preview = (rgba_data.astype(np.float32) / 65535.0 * 255.0).astype(np.uint8)
                mask_map = Image.fromarray(rgba_8bit_preview, 'RGBA')
            else:  # 32位
                # 转换为8位以便预览和保存
                rgba_8bit = (rgba_data * 255).astype(np.uint8)
                mask_map = Image.fromarray(rgba_8bit, 'RGBA')

            self.log_message("✓ Mask Map 合成完成")

            # 预览
            self.preview_texture_from_image(mask_map, "生成的 Mask Map")

            # 询问保存位置
            # 使用工作目录的最后一层目录名作为默认文件名
            if self.current_workdir:
                dir_name = os.path.basename(os.path.normpath(self.current_workdir))
                default_name = "{}_MaskMap.png".format(dir_name)
                initial_dir = self.current_workdir
            else:
                default_name = "MaskMap.png"
                initial_dir = None

            save_path = filedialog.asksaveasfilename(
                title="保存 Mask Map",
                defaultextension=".png",
                initialfile=default_name,
                initialdir=initial_dir,
                filetypes=[("PNG 文件", "*.png"), ("所有文件", "*.*")]
            )

            if not save_path:
                self.log_message("用户取消保存")
                return

            # 保存
            if output_bit_depth == 16:
                # 16位PNG需要用特殊方式保存
                try:
                    import cv2
                    # OpenCV使用BGR顺序，需要转换RGBA -> BGRA
                    bgra_data = np.zeros_like(rgba_data)
                    bgra_data[:, :, 0] = rgba_data[:, :, 2]  # B
                    bgra_data[:, :, 1] = rgba_data[:, :, 1]  # G
                    bgra_data[:, :, 2] = rgba_data[:, :, 0]  # R
                    bgra_data[:, :, 3] = rgba_data[:, :, 3]  # A
                    # cv2.imwrite不支持非ASCII路径，使用imencode + 文件写入方式
                    success, encoded = cv2.imencode('.png', bgra_data.astype(np.uint16))
                    if success:
                        with open(save_path, 'wb') as f:
                            f.write(encoded.tobytes())
                    else:
                        raise Exception("OpenCV编码失败")
                    self.log_message("✓ 使用OpenCV保存16位PNG")
                except ImportError:
                    # 尝试使用png库
                    try:
                        import png
                        # pypng需要将数据reshape为(height, width*channels)的格式
                        reshaped = rgba_data.reshape(height, width * 4)
                        writer = png.Writer(width=width, height=height, bitdepth=16, alpha=True, greyscale=False)
                        with open(save_path, 'wb') as f:
                            writer.write(f, reshaped.astype(np.uint16))
                        self.log_message("✓ 使用pypng保存16位PNG")
                    except ImportError:
                        # 回退到PIL（但会变成8位）
                        mask_map.save(save_path, format='PNG')
                        self.log_message("⚠ 未安装cv2或pypng，保存为8位PNG（建议安装opencv-python或pypng以保持16位）")
            else:
                mask_map.save(save_path, format='PNG')

            file_size = os.path.getsize(save_path) / 1024  # KB
            self.log_message("✓ Mask Map 已保存: {}".format(save_path))
            self.log_message("文件大小: {:.1f} KB".format(file_size))
            self.log_message("=== 生成完成 ===")

            messagebox.showinfo(
                "成功",
                "Mask Map 已生成!\n\n保存位置:\n{}\n\n文件大小: {:.1f} KB".format(save_path, file_size)
            )

        except Exception as e:
            self.log_message("错误: 生成失败 - {}".format(str(e)))
            messagebox.showerror("错误", "生成 Mask Map 失败:\n{}".format(str(e)))

    def preview_texture_from_image(self, img, name):
        """预览PIL图像对象"""
        try:
            # 缩放到预览大小
            canvas_width = self.preview_canvas.winfo_width()
            canvas_height = self.preview_canvas.winfo_height()

            if canvas_width <= 1:
                canvas_width = 400
            if canvas_height <= 1:
                canvas_height = 300

            # 复制图像以避免修改原图
            preview_img = img.copy()
            preview_img.thumbnail((canvas_width - 20, canvas_height - 20), Image.Resampling.LANCZOS)

            # 转换为PhotoImage
            photo = ImageTk.PhotoImage(preview_img)

            # 显示到画布
            self.preview_canvas.delete("all")
            x = canvas_width // 2
            y = canvas_height // 2
            self.preview_canvas.create_image(x, y, image=photo)

            # 保持引用
            self.preview_image = photo

            # 更新说明
            preview_info = "预览: {}\n尺寸: {}x{}".format(name, img.size[0], img.size[1])
            self.preview_label.config(text=preview_info)

        except Exception as e:
            self.log_message("错误: 预览失败 - {}".format(str(e)))

    # ========== Mask Map 检查器 ==========
    def inspect_mask_map(self):
        """选择并检查 Mask Map 文件"""
        file_path = filedialog.askopenfilename(
            title="选择 Mask Map 文件",
            filetypes=[
                ("图像文件", "*.png *.jpg *.jpeg *.tga *.bmp *.tif *.tiff"),
                ("所有文件", "*.*")
            ]
        )

        if not file_path:
            return

        self.process_mask_inspection(file_path, os.path.basename(file_path))

    def inspect_from_list(self):
        """从贴图列表选择文件进行检查"""
        selected_indices = self.texture_listbox.curselection()
        if not selected_indices:
            messagebox.showinfo("提示", "请先在贴图列表中选择一个文件")
            return

        selected_file = self.texture_listbox.get(selected_indices[0])
        texture_path = os.path.join(self.current_workdir, selected_file)

        self.process_mask_inspection(texture_path, selected_file)

    def process_mask_inspection(self, file_path, file_name):
        """处理 Mask Map 检查，支持8位和16位图像"""
        try:
            # 优先使用OpenCV读取，因为它能正确处理16位PNG
            img_array = None
            try:
                import cv2
                # cv2.IMREAD_UNCHANGED 保留原始位深度和通道
                img_array = cv2.imread(file_path, cv2.IMREAD_UNCHANGED)
                if img_array is not None:
                    # OpenCV读取为BGR/BGRA，转换为RGB/RGBA
                    if len(img_array.shape) == 3:
                        if img_array.shape[2] == 4:
                            img_array = cv2.cvtColor(img_array, cv2.COLOR_BGRA2RGBA)
                        elif img_array.shape[2] == 3:
                            img_array = cv2.cvtColor(img_array, cv2.COLOR_BGR2RGB)
            except ImportError:
                pass

            # 如果OpenCV失败，尝试imageio
            if img_array is None and HAS_IMAGEIO:
                img_array = iio.imread(file_path)

            # 如果都失败，回退到PIL
            if img_array is None:
                img = Image.open(file_path)
                img_array = np.array(img)

            # 检测位深度
            dtype = img_array.dtype
            if dtype == np.uint8:
                bit_depth = 8
                max_val = 255
            elif dtype == np.uint16:
                bit_depth = 16
                max_val = 65535
            elif dtype in (np.float32, np.float64):
                bit_depth = 32
                max_val = 1.0
            else:
                bit_depth = 8
                max_val = 255

            # 如果勾选了强制16位，覆盖检测结果
            if self.inspector_force_16bit.get() and bit_depth == 8:
                # 将8位数据扩展到16位
                img_array = img_array.astype(np.uint16) * 257  # 0-255 -> 0-65535
                bit_depth = 16
                max_val = 65535
                dtype = np.uint16

            # 获取图像尺寸和通道数
            if len(img_array.shape) == 2:
                # 灰度图
                height, width = img_array.shape
                num_channels = 1
            else:
                height, width = img_array.shape[:2]
                num_channels = img_array.shape[2]

            self.log_message("=== 检查 Mask Map ===")
            self.log_message("文件: {}".format(file_name))
            self.log_message("尺寸: {}x{}".format(width, height))
            self.log_message("通道数: {}".format(num_channels))
            self.log_message("位深度: {} 位 ({})".format(bit_depth, dtype))

            # 更新标签
            self.inspector_label.config(
                text="正在检查: {}\n尺寸: {}x{}\n位深度: {} 位\n通道数: {}".format(
                    file_name, width, height, bit_depth, num_channels
                ),
                foreground="green"
            )

            # 根据通道数分离数据
            if num_channels == 1:
                # 灰度图 - 四个通道都用同一数据
                channels_data = {
                    "R": img_array,
                    "G": img_array,
                    "B": img_array,
                    "A": np.full_like(img_array, max_val)
                }
                self.log_message("(灰度图，所有通道使用相同数据)")
            elif num_channels == 3:
                # RGB图像
                channels_data = {
                    "R": img_array[:, :, 0],
                    "G": img_array[:, :, 1],
                    "B": img_array[:, :, 2],
                    "A": np.full((height, width), max_val, dtype=dtype)
                }
                self.log_message("(RGB图，A通道填充为满值)")
            else:  # 4通道 RGBA
                channels_data = {
                    "R": img_array[:, :, 0],
                    "G": img_array[:, :, 1],
                    "B": img_array[:, :, 2],
                    "A": img_array[:, :, 3]
                }

            # 保存原始位深度数据用于导出
            self.last_inspected_bit_depth = bit_depth
            self.last_inspected_channels_raw = {}

            for channel_id, channel_data in channels_data.items():
                # 保存原始数据用于导出
                self.last_inspected_channels_raw[channel_id] = channel_data.copy()

                # 计算统计信息（使用原始值范围）
                min_val_ch = np.min(channel_data)
                max_val_ch = np.max(channel_data)
                mean_val_ch = np.mean(channel_data)

                if bit_depth == 16:
                    self.log_message(
                        "通道 {}: min={}, max={}, mean={:.1f} (16位范围0-65535)".format(
                            channel_id, min_val_ch, max_val_ch, mean_val_ch
                        )
                    )
                else:
                    self.log_message(
                        "通道 {}: min={}, max={}, mean={:.1f}".format(
                            channel_id, min_val_ch, max_val_ch, mean_val_ch
                        )
                    )

                # 转换为8位用于显示预览
                if bit_depth == 16:
                    display_data = (channel_data.astype(np.float32) / 65535.0 * 255.0).astype(np.uint8)
                elif bit_depth == 32:
                    display_data = (np.clip(channel_data, 0, 1) * 255.0).astype(np.uint8)
                else:
                    display_data = channel_data.astype(np.uint8)

                channel_img = Image.fromarray(display_data, mode='L')

                # 显示到对应画布
                self.display_channel_preview(channel_id, channel_img)

            # 保存检查数据（8位版本用于旧的导出逻辑兼容）
            self.last_inspected_file = file_path
            self.last_inspected_channels = {}
            for ch, data in channels_data.items():
                if bit_depth == 16:
                    data_8bit = (data.astype(np.float32) / 65535.0 * 255.0).astype(np.uint8)
                elif bit_depth == 32:
                    data_8bit = (np.clip(data, 0, 1) * 255.0).astype(np.uint8)
                else:
                    data_8bit = data.astype(np.uint8)
                self.last_inspected_channels[ch] = Image.fromarray(data_8bit, mode='L')

            self.log_message("✓ 检查完成")

        except Exception as e:
            messagebox.showerror("错误", "检查失败:\n{}".format(str(e)))
            self.log_message("错误: 检查失败 - {}".format(str(e)))

    def display_channel_preview(self, channel_id, img):
        """在通道预览画布上显示图像"""
        try:
            canvas = self.channel_canvases[channel_id]

            # 获取画布大小
            canvas_width = canvas.winfo_width()
            canvas_height = canvas.winfo_height()

            if canvas_width <= 1:
                canvas_width = 120
            if canvas_height <= 1:
                canvas_height = 120

            # 缩放图像
            preview_img = img.copy()
            preview_img.thumbnail((canvas_width - 10, canvas_height - 10), Image.Resampling.LANCZOS)

            # 转换为 PhotoImage
            photo = ImageTk.PhotoImage(preview_img)

            # 显示到画布
            canvas.delete("all")
            x = canvas_width // 2
            y = canvas_height // 2
            canvas.create_image(x, y, image=photo)

            # 保持引用
            self.channel_images[channel_id] = photo

        except Exception as e:
            self.log_message("错误: 通道预览失败 - {}".format(str(e)))

    def export_separated_channels(self):
        """导出分离的通道文件，支持保持原始位深度"""
        if not self.last_inspected_channels:
            messagebox.showinfo("提示", "请先检查一张 Mask Map")
            return

        # 获取原始位深度
        bit_depth = getattr(self, 'last_inspected_bit_depth', 8)
        has_raw_data = hasattr(self, 'last_inspected_channels_raw') and self.last_inspected_channels_raw

        # 如果是高位深度，询问用户是否保持原始位深度
        export_bit_depth = 8
        if bit_depth > 8 and has_raw_data:
            result = messagebox.askyesnocancel(
                "选择导出位深度",
                "原始图像为 {} 位。\n\n是 - 导出为 {} 位（保持原始精度）\n否 - 导出为 8 位（标准）\n取消 - 取消导出".format(
                    bit_depth, bit_depth
                )
            )
            if result is None:
                return
            export_bit_depth = bit_depth if result else 8

        # 直接保存到源文件所在目录
        save_dir = os.path.dirname(self.last_inspected_file)

        try:
            base_name = os.path.splitext(os.path.basename(self.last_inspected_file))[0]
            self.log_message("=== 导出分离通道 ===")
            self.log_message("导出位深度: {} 位".format(export_bit_depth))

            channel_names = {
                "R": "Metallic",
                "G": "AO",
                "B": "Height",
                "A": "Smoothness"
            }

            for channel_id in ["R", "G", "B", "A"]:
                file_name = "{}_{}.png".format(base_name, channel_names[channel_id])
                file_path = os.path.join(save_dir, file_name)

                if export_bit_depth == 16 and has_raw_data:
                    # 导出16位
                    channel_data = self.last_inspected_channels_raw[channel_id]
                    try:
                        import cv2
                        cv2.imwrite(file_path, channel_data.astype(np.uint16))
                        self.log_message("✓ 已保存 (16位): {}".format(file_name))
                    except ImportError:
                        try:
                            import png
                            height, width = channel_data.shape
                            writer = png.Writer(width=width, height=height, bitdepth=16, greyscale=True)
                            with open(file_path, 'wb') as f:
                                writer.write(f, channel_data.astype(np.uint16))
                            self.log_message("✓ 已保存 (16位): {}".format(file_name))
                        except ImportError:
                            # 回退到8位
                            channel_img = self.last_inspected_channels[channel_id]
                            channel_img.save(file_path, format='PNG')
                            self.log_message("⚠ 已保存 (8位，缺少cv2/pypng): {}".format(file_name))
                else:
                    # 导出8位
                    channel_img = self.last_inspected_channels[channel_id]
                    channel_img.save(file_path, format='PNG')
                    self.log_message("✓ 已保存: {}".format(file_name))

            self.log_message("✓ 导出完成")
            messagebox.showinfo("成功", "已导出所有通道到:\n{}".format(save_dir))

        except Exception as e:
            messagebox.showerror("错误", "导出失败:\n{}".format(str(e)))
            self.log_message("错误: 导出失败 - {}".format(str(e)))


if __name__ == "__main__":
    root = tk.Tk()
    app = MaskMapGeneratorApp(root)
    root.mainloop()
