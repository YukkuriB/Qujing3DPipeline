"""
AI 3D Model Generator Tool
基于 Tripo3D API 的3D模型生成工具
功能：
- 3D模型生成与导出
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
from PIL import Image, ImageTk
import os
import json
import io
import time
import requests
import threading
from datetime import datetime
import subprocess
import sys

# 尝试导入boto3（STS上传需要）
try:
    import boto3
    from botocore.config import Config
    BOTO3_AVAILABLE = True
except ImportError:
    BOTO3_AVAILABLE = False


class Model3DGeneratorApp:
    """AI 3D模型生成应用"""

    def __init__(self, root):
        self.root = root
        self.root.title("曲径 - 3D模型生成")
        self.root.geometry("1600x967")  # 高度+67px适应header

        # 设置窗口图标
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Assets", "QujingIcon.png")
        if os.path.exists(icon_path):
            icon_image = Image.open(icon_path)
            icon_photo = ImageTk.PhotoImage(icon_image)
            self.root.iconphoto(True, icon_photo)
            self._icon_photo = icon_photo  # 保持引用防止垃圾回收

        # API 配置
        self.api_key = ""
        self.api_base_url = "https://api.tripo3d.ai/v2/openapi"

        # 代理配置 - 默认禁用，从配置文件加载
        self.proxy_address = "127.0.0.1:1019"  # 默认代理地址
        self.proxy_enabled = False  # 默认禁用代理
        self.proxies = {}  # 实际使用的代理字典

        # 配置文件
        self.config_file = "3d_generator_config.json"
        self.history_file = "3d_generator_history.json"
        self.presets_file = "3d_generator_presets.json"  # 预设存储
        self.last_session_file = "3d_generator_last_session.json"  # 上次会话设置
        self.presets = {}  # 预设字典

        # 当前状态
        self.current_image_path = None
        self.current_image_data = None
        self.current_image_token = None
        self.current_image_bucket = None  # STS模式下的bucket名称
        self.current_image_key = None  # STS模式下的resource_uri
        self.is_sts_upload = False  # 标记是否为STS模式上传
        self.current_task_id = None
        self.current_task_status = None
        self.current_convert_format = None  # 当前转换格式
        self.generated_models = []  # 生成的模型列表
        self.task_history = []  # 任务历史

        # 工作目录管理
        self.current_workdir = None  # 当前工作目录（不持久化）
        self.concept_images = []  # 从01_Concepts加载的图片列表 [{path, data, thumbnail}, ...]
        self.selected_concept_index = None  # 选中的concept图片索引
        self.photo_references = []  # 保持PhotoImage对象引用，防止垃圾回收

        # 加载配置
        self.load_config()
        self.load_history()
        self.load_presets()  # 加载预设

        # 创建界面
        self.setup_ui()

        # 加载上次会话设置（必须在UI创建后加载）
        self.load_last_session()

        # 绑定窗口关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def setup_ui(self):
        """创建用户界面"""
        # Header栏 - 67px高，白底，贯通左右
        header_frame = tk.Frame(self.root, height=67, bg='white')
        header_frame.pack(fill=tk.X, side=tk.TOP)
        header_frame.pack_propagate(False)

        # 左侧：职能文字标签
        func_label = tk.Label(header_frame, text="3D模型生成",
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

        # 左侧面板：配置区域
        left_panel = ttk.Frame(main_container)
        main_container.add(left_panel, weight=1)

        # 中间面板：图片预览区
        middle_panel = ttk.Frame(main_container)
        main_container.add(middle_panel, weight=1)

        # 右侧面板：历史记录区
        right_panel = ttk.Frame(main_container)
        main_container.add(right_panel, weight=1)

        # ========== 左侧面板 ==========
        self.setup_api_section(left_panel)
        self.setup_workdir_section(left_panel)
        self.setup_image_section(left_panel)
        self.setup_generation_section(left_panel)

        # ========== 中间面板 ==========
        self.setup_preview_section(middle_panel)
        self.setup_status_section(middle_panel)

        # ========== 右侧面板 ==========
        self.setup_history_section(right_panel)

    def setup_api_section(self, parent):
        """API Key 配置区"""
        api_frame = ttk.LabelFrame(parent, text="Tripo3D API 配置", padding=10)
        api_frame.pack(fill=tk.X, padx=5, pady=5)

        # API Key 配置
        ttk.Label(api_frame, text="API Key:").grid(row=0, column=0, sticky=tk.W, pady=5)

        self.api_key_entry = ttk.Entry(api_frame, width=40, show="*")
        self.api_key_entry.grid(row=0, column=1, sticky=tk.EW, padx=5)
        if self.api_key:
            self.api_key_entry.insert(0, self.api_key)

        ttk.Button(api_frame, text="设置", command=self.set_api_key).grid(row=0, column=2, padx=5)

        # 连接状态
        initial_status = "状态: 已配置" if self.api_key else "状态: 未配置"
        initial_color = "green" if self.api_key else "red"
        self.api_status_label = ttk.Label(api_frame, text=initial_status, foreground=initial_color)
        self.api_status_label.grid(row=1, column=0, columnspan=3, sticky=tk.W, pady=5)

        # 代理配置
        proxy_frame = ttk.Frame(api_frame)
        proxy_frame.grid(row=2, column=0, columnspan=3, sticky=tk.EW, pady=5)

        ttk.Label(proxy_frame, text="代理地址:").pack(side=tk.LEFT)
        self.proxy_entry = ttk.Entry(proxy_frame, width=25)
        self.proxy_entry.pack(side=tk.LEFT, padx=5)
        # 显示当前代理设置（从配置加载）
        self.proxy_entry.insert(0, self.proxy_address)

        # 代理启用开关（从配置加载状态）
        self.proxy_enabled_var = tk.BooleanVar(value=self.proxy_enabled)
        self.proxy_checkbox = ttk.Checkbutton(proxy_frame, text="启用",
                                               variable=self.proxy_enabled_var,
                                               command=self.toggle_proxy)
        self.proxy_checkbox.pack(side=tk.LEFT, padx=5)
        ttk.Button(proxy_frame, text="设置", command=self.set_proxy).pack(side=tk.LEFT, padx=2)

        # 代理状态
        if self.proxy_enabled:
            proxy_status_text = f"代理: {self.proxy_address} (已启用)"
            proxy_status_color = "green"
        else:
            proxy_status_text = f"代理: {self.proxy_address} (已禁用)" if self.proxy_address else "代理: 未设置"
            proxy_status_color = "orange" if self.proxy_address else "gray"
        self.proxy_status_label = ttk.Label(api_frame, text=proxy_status_text, foreground=proxy_status_color)
        self.proxy_status_label.grid(row=3, column=0, columnspan=3, sticky=tk.W, pady=5)

        # 预设管理按钮
        preset_btn_frame = ttk.Frame(api_frame)
        preset_btn_frame.grid(row=4, column=0, columnspan=3, sticky=tk.EW, pady=(10, 0))
        ttk.Button(preset_btn_frame, text="📋 预设管理", command=self.open_preset_manager).pack(fill=tk.X)

        # STS上传模式选项
        sts_frame = ttk.Frame(api_frame)
        sts_frame.grid(row=5, column=0, columnspan=3, sticky=tk.EW, pady=5)
        self.sts_upload_var = tk.BooleanVar(value=True)  # 默认启用STS上传
        self.sts_checkbox = ttk.Checkbutton(sts_frame, text="使用STS上传模式 (推荐，更稳定)",
                                            variable=self.sts_upload_var,
                                            command=self.toggle_sts_mode)
        self.sts_checkbox.pack(side=tk.LEFT, padx=5)
        # STS状态提示
        sts_status = "已启用" if BOTO3_AVAILABLE else "不可用(需安装boto3)"
        sts_color = "green" if BOTO3_AVAILABLE else "red"
        self.sts_status_label = ttk.Label(sts_frame, text=sts_status, foreground=sts_color)
        self.sts_status_label.pack(side=tk.LEFT, padx=5)
        # 如果boto3不可用，禁用复选框
        if not BOTO3_AVAILABLE:
            self.sts_upload_var.set(False)
            self.sts_checkbox.config(state=tk.DISABLED)

        api_frame.columnconfigure(1, weight=1)

    def setup_workdir_section(self, parent):
        """工作目录配置区"""
        workdir_frame = ttk.LabelFrame(parent, text="3D项目工作目录", padding=10)
        workdir_frame.pack(fill=tk.X, padx=5, pady=5)

        # 工作目录输入
        ttk.Label(workdir_frame, text="工作目录:").grid(row=0, column=0, sticky=tk.W, pady=5)

        self.workdir_entry = ttk.Entry(workdir_frame, width=40)
        self.workdir_entry.grid(row=0, column=1, sticky=tk.EW, padx=5)
        if self.current_workdir:
            self.workdir_entry.insert(0, self.current_workdir)

        # 按钮组
        btn_frame = ttk.Frame(workdir_frame)
        btn_frame.grid(row=0, column=2, padx=5)

        ttk.Button(btn_frame, text="粘贴", command=self.paste_workdir, width=6).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="设置", command=self.set_workdir, width=6).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="清除", command=self.clear_workdir, width=6).pack(side=tk.LEFT, padx=2)

        # 状态标签
        self.workdir_status_label = ttk.Label(
            workdir_frame,
            text="状态: 未设置" if not self.current_workdir else f"状态: {self.current_workdir}",
            foreground="gray" if not self.current_workdir else "green",
            wraplength=400
        )
        self.workdir_status_label.grid(row=1, column=0, columnspan=3, sticky=tk.W, pady=5)

        # 提示信息
        tip_label = ttk.Label(
            workdir_frame,
            text="提示: 设置后会加载01_Concepts中的图片，下载模型将保存到02_HighPoly",
            foreground="gray",
            font=("Arial", 8),
            wraplength=400
        )
        tip_label.grid(row=2, column=0, columnspan=3, sticky=tk.W, pady=2)

        workdir_frame.columnconfigure(1, weight=1)

    def setup_image_section(self, parent):
        """图片选择区"""
        image_frame = ttk.LabelFrame(parent, text="输入图片", padding=10)
        image_frame.pack(fill=tk.X, padx=5, pady=5)

        # 选择和上传图片
        btn_frame = ttk.Frame(image_frame)
        btn_frame.pack(fill=tk.X, pady=5)

        ttk.Button(btn_frame, text="选择图片", command=self.select_image).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="上传到Tripo3D", command=self.upload_image, state=tk.DISABLED).pack(side=tk.LEFT, padx=5)
        self.upload_btn = btn_frame.winfo_children()[1]

        # 图片信息显示
        self.image_info_label = ttk.Label(image_frame, text="未选择图片", foreground="gray")
        self.image_info_label.pack(pady=5)

        # 上传状态
        self.upload_status_label = ttk.Label(image_frame, text="", foreground="blue")
        self.upload_status_label.pack(pady=5)

        # Concepts图片预览区
        preview_label_frame = ttk.LabelFrame(image_frame, text="Concepts图片预览", padding=5)
        preview_label_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        # 创建Canvas和滚动条
        canvas_container = ttk.Frame(preview_label_frame)
        canvas_container.pack(fill=tk.BOTH, expand=True)

        self.concepts_canvas = tk.Canvas(canvas_container, bg="gray90", height=150, highlightthickness=1)
        concepts_scrollbar = ttk.Scrollbar(canvas_container, orient=tk.HORIZONTAL, command=self.concepts_canvas.xview)
        self.concepts_canvas.configure(xscrollcommand=concepts_scrollbar.set)

        concepts_scrollbar.pack(side=tk.BOTTOM, fill=tk.X)
        self.concepts_canvas.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # 创建Frame用于放置图像
        self.concepts_frame = ttk.Frame(self.concepts_canvas)
        self.concepts_canvas_window = self.concepts_canvas.create_window((0, 0), window=self.concepts_frame, anchor=tk.NW)

        # 绑定Canvas大小变化
        self.concepts_frame.bind("<Configure>", lambda e: self.concepts_canvas.configure(scrollregion=self.concepts_canvas.bbox("all")))

        # 默认提示
        self.concepts_placeholder = ttk.Label(
            self.concepts_frame,
            text="设置工作目录后，01_Concepts中的图片将显示在这里",
            foreground="gray"
        )
        self.concepts_placeholder.pack(pady=20)

    def setup_generation_section(self, parent):
        """3D模型生成配置区"""
        gen_frame = ttk.LabelFrame(parent, text="3D模型生成配置", padding=10)
        gen_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        row = 0

        # 生成模式选择
        ttk.Label(gen_frame, text="生成模式:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self.mode_var = tk.StringVar(value="image_to_model")
        mode_combo = ttk.Combobox(gen_frame, textvariable=self.mode_var,
                                  values=["image_to_model", "text_to_model"],
                                  state="readonly", width=20)
        mode_combo.grid(row=row, column=1, sticky=tk.EW, padx=5, pady=5)
        row += 1

        # 模型版本选择
        ttk.Label(gen_frame, text="模型版本:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self.model_version_var = tk.StringVar(value="v3.1-20260211")
        version_combo = ttk.Combobox(gen_frame, textvariable=self.model_version_var,
                                     values=["P1-20260311", "v3.1-20260211", "v3.0-20250812",
                                             "Turbo-v1.0-20250506", "v2.5-20250123",
                                             "v2.0-20240919", "v1.4-20240625"],
                                     state="readonly", width=20)
        version_combo.grid(row=row, column=1, sticky=tk.EW, padx=5, pady=5)
        row += 1

        # 文字描述输入（用于text_to_model模式）
        ttk.Label(gen_frame, text="提示词:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self.prompt_text = scrolledtext.ScrolledText(gen_frame, height=3, wrap=tk.WORD, font=("Arial", 9))
        self.prompt_text.grid(row=row, column=1, sticky=tk.EW, padx=5, pady=5)
        self.prompt_text.insert(tk.END, "a small cat")
        row += 1

        # 负面提示词
        ttk.Label(gen_frame, text="负面提示词:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self.negative_prompt_entry = ttk.Entry(gen_frame, width=25)
        self.negative_prompt_entry.grid(row=row, column=1, sticky=tk.EW, padx=5, pady=5)
        self.negative_prompt_entry.insert(0, "low quality, blurry")
        row += 1

        # 模型类型选择
        ttk.Label(gen_frame, text="模型类型:").grid(row=row, column=0, sticky=tk.W, pady=5)
        type_frame = ttk.Frame(gen_frame)
        type_frame.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)
        self.model_type_var = tk.StringVar(value="white_model")
        ttk.Radiobutton(type_frame, text="白膜(无纹理)", variable=self.model_type_var,
                       value="white_model").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(type_frame, text="带纹理", variable=self.model_type_var,
                       value="textured").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(type_frame, text="带PBR", variable=self.model_type_var,
                       value="pbr").pack(side=tk.LEFT, padx=5)
        row += 1

        # Quad Mesh选项（强制FBX输出）
        ttk.Label(gen_frame, text="网格类型:").grid(row=row, column=0, sticky=tk.W, pady=5)
        mesh_frame = ttk.Frame(gen_frame)
        mesh_frame.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)
        self.quad_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(mesh_frame, text="Quad Mesh (强制FBX格式)",
                       variable=self.quad_var).pack(side=tk.LEFT, padx=5)
        row += 1

        # Geometry Quality (仅v3.0+)
        ttk.Label(gen_frame, text="几何质量:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self.geometry_quality_var = tk.StringVar(value="standard")
        quality_combo = ttk.Combobox(gen_frame, textvariable=self.geometry_quality_var,
                                     values=["standard", "detailed"],
                                     state="readonly", width=20)
        quality_combo.grid(row=row, column=1, sticky=tk.EW, padx=5, pady=5)
        row += 1

        # Face Limit
        ttk.Label(gen_frame, text="面数限制:").grid(row=row, column=0, sticky=tk.W, pady=5)
        face_frame = ttk.Frame(gen_frame)
        face_frame.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)
        self.face_limit_var = tk.StringVar(value="10000")
        ttk.Entry(face_frame, textvariable=self.face_limit_var, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Label(face_frame, text="(Quad: 500-8000, 其他: 1000-16000, 留空自动)").pack(side=tk.LEFT)
        row += 1

        # Texture Alignment (仅v2.0+)
        ttk.Label(gen_frame, text="纹理对齐:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self.texture_alignment_var = tk.StringVar(value="original_image")
        align_combo = ttk.Combobox(gen_frame, textvariable=self.texture_alignment_var,
                                   values=["original_image", "geometry"],
                                   state="readonly", width=20)
        align_combo.grid(row=row, column=1, sticky=tk.EW, padx=5, pady=5)
        row += 1

        # 其他选项
        options_frame = ttk.Frame(gen_frame)
        options_frame.grid(row=row, column=0, columnspan=2, sticky=tk.W, padx=5, pady=5)
        self.auto_size_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(options_frame, text="自动缩放到真实尺寸",
                       variable=self.auto_size_var).pack(side=tk.LEFT, padx=5)
        row += 1

        # 自动格式转换选项
        ttk.Label(gen_frame, text="自动转换格式:").grid(row=row, column=0, sticky=tk.W, pady=5)
        convert_frame = ttk.Frame(gen_frame)
        convert_frame.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)

        self.auto_convert_var = tk.BooleanVar(value=False)
        self.convert_checkbox = ttk.Checkbutton(convert_frame, text="启用",
                                               variable=self.auto_convert_var,
                                               command=self.toggle_convert_options)
        self.convert_checkbox.pack(side=tk.LEFT, padx=5)

        self.convert_format_var = tk.StringVar(value="GLTF")
        self.convert_format_combo = ttk.Combobox(convert_frame, textvariable=self.convert_format_var,
                                                values=["GLTF", "USDZ", "FBX", "OBJ", "STL", "3MF"],
                                                state="disabled", width=10)
        self.convert_format_combo.pack(side=tk.LEFT, padx=5)
        row += 1

        # 转换高级选项
        ttk.Label(gen_frame, text="转换选项:").grid(row=row, column=0, sticky=tk.W, pady=5)
        convert_options_frame = ttk.Frame(gen_frame)
        convert_options_frame.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)

        self.convert_quad_var = tk.BooleanVar(value=False)
        self.convert_quad_check = ttk.Checkbutton(convert_options_frame, text="Quad重拓扑",
                                                 variable=self.convert_quad_var, state=tk.DISABLED)
        self.convert_quad_check.pack(side=tk.LEFT, padx=2)

        self.convert_flatten_var = tk.BooleanVar(value=False)
        self.convert_flatten_check = ttk.Checkbutton(convert_options_frame, text="底部平整化",
                                                    variable=self.convert_flatten_var, state=tk.DISABLED)
        self.convert_flatten_check.pack(side=tk.LEFT, padx=2)

        self.convert_pivot_var = tk.BooleanVar(value=False)
        self.convert_pivot_check = ttk.Checkbutton(convert_options_frame, text="中心底部枢轴",
                                                  variable=self.convert_pivot_var, state=tk.DISABLED)
        self.convert_pivot_check.pack(side=tk.LEFT, padx=2)
        row += 1

        # 生成按钮
        self.generate_btn = ttk.Button(
            gen_frame,
            text="生成3D模型",
            command=self.generate_model,
            state=tk.DISABLED
        )
        self.generate_btn.grid(row=row, column=0, columnspan=2, sticky=tk.EW, pady=15, padx=5)

        gen_frame.columnconfigure(1, weight=1)

    def setup_preview_section(self, parent):
        """图片预览区"""
        preview_frame = ttk.LabelFrame(parent, text="图片预览", padding=10)
        preview_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 画布
        self.preview_canvas = tk.Canvas(preview_frame, bg="gray85", relief=tk.SUNKEN, bd=2)
        self.preview_canvas.pack(fill=tk.BOTH, expand=True)

        # 默认提示文字
        self.preview_canvas.create_text(
            300, 200,
            text="图片预览区域\n支持格式: JPEG, PNG, WebP\n尺寸: 20px - 6000px",
            font=("Arial", 12),
            fill="gray50",
            tags="placeholder"
        )

    def setup_status_section(self, parent):
        """任务状态区"""
        status_frame = ttk.LabelFrame(parent, text="任务状态", padding=10)
        status_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 任务信息显示
        info_frame = ttk.Frame(status_frame)
        info_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(info_frame, text="任务ID:", font=("Arial", 9, "bold")).grid(row=0, column=0, sticky=tk.W, pady=3)
        self.task_id_label = ttk.Label(info_frame, text="无", foreground="gray")
        self.task_id_label.grid(row=0, column=1, sticky=tk.W, padx=5, pady=3)

        ttk.Label(info_frame, text="状态:", font=("Arial", 9, "bold")).grid(row=1, column=0, sticky=tk.W, pady=3)
        self.task_status_label = ttk.Label(info_frame, text="等待中", foreground="gray")
        self.task_status_label.grid(row=1, column=1, sticky=tk.W, padx=5, pady=3)

        ttk.Label(info_frame, text="进度:", font=("Arial", 9, "bold")).grid(row=2, column=0, sticky=tk.W, pady=3)
        self.progress_label = ttk.Label(info_frame, text="0%", foreground="gray")
        self.progress_label.grid(row=2, column=1, sticky=tk.W, padx=5, pady=3)

        # 进度条
        self.progress_bar = ttk.Progressbar(info_frame, mode='indeterminate', length=300)
        self.progress_bar.grid(row=3, column=0, columnspan=2, sticky=tk.EW, pady=10, padx=5)

        # 日志信息
        ttk.Label(status_frame, text="详细日志:", font=("Arial", 9, "bold")).pack(anchor=tk.W, pady=(10, 5))
        self.log_text = scrolledtext.ScrolledText(status_frame, height=8, wrap=tk.WORD, font=("Courier", 8))
        self.log_text.pack(fill=tk.BOTH, expand=True)

        info_frame.columnconfigure(1, weight=1)

    def setup_history_section(self, parent):
        """历史记录区"""
        history_frame = ttk.LabelFrame(parent, text="历史记录与下载", padding=10)
        history_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 操作按钮（第一行）
        btn_frame = ttk.Frame(history_frame)
        btn_frame.pack(fill=tk.X, pady=(0, 5))

        ttk.Button(btn_frame, text="刷新列表", command=self.refresh_history).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="下载高模", command=self.download_highpoly_model).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="下载低模", command=self.download_lowpoly_model).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="下载UV模", command=self.download_uv_model).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="转为低模", command=self.convert_to_lowpoly).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="清空历史", command=self.clear_history).pack(side=tk.LEFT, padx=2)

        # 转换按钮（第二行）
        convert_frame = ttk.Frame(history_frame)
        convert_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Button(convert_frame, text="转换高模到OBJ", command=self.convert_highpoly_to_obj).pack(side=tk.LEFT, padx=2)
        ttk.Button(convert_frame, text="转换低模到OBJ", command=self.convert_lowpoly_to_obj).pack(side=tk.LEFT, padx=2)
        ttk.Button(convert_frame, text="转换UV模到OBJ", command=self.convert_uv_to_obj).pack(side=tk.LEFT, padx=2)
        ttk.Button(convert_frame, text="重拓扑", command=self.retopology_model).pack(side=tk.LEFT, padx=2)

        # 历史列表
        list_frame = ttk.Frame(history_frame)
        list_frame.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.history_listbox = tk.Listbox(
            list_frame,
            yscrollcommand=scrollbar.set,
            font=("Courier", 9),
            height=15
        )
        self.history_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.history_listbox.yview)

        # 刷新历史列表
        self.refresh_history()

    # ========== 配置管理 ==========
    def load_config(self):
        """加载配置文件"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.api_key = config.get("api_key", "")
                    # 加载代理配置
                    self.proxy_address = config.get("proxy_address", "127.0.0.1:1019")
                    self.proxy_enabled = config.get("proxy_enabled", False)
                    # 根据启用状态设置代理
                    if self.proxy_enabled and self.proxy_address:
                        proxy_url = f"http://{self.proxy_address}" if not self.proxy_address.startswith("http") else self.proxy_address
                        self.proxies = {"http": proxy_url, "https": proxy_url}
                    else:
                        self.proxies = {}
            except Exception as e:
                print(f"加载配置失败: {e}")

    def save_config(self):
        """保存配置到文件"""
        try:
            config = {
                "api_key": self.api_key,
                "api_base_url": self.api_base_url,
                "proxy_address": self.proxy_address,
                "proxy_enabled": self.proxy_enabled
            }
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存配置失败: {e}")

    def load_history(self):
        """加载历史记录"""
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    self.task_history = json.load(f)
            except Exception as e:
                print(f"加载历史失败: {e}")
                self.task_history = []

    def save_history(self):
        """保存历史记录"""
        try:
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(self.task_history, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存历史失败: {e}")

    # ========== API 操作 ==========
    def set_api_key(self):
        """设置 API Key"""
        api_key = self.api_key_entry.get().strip()

        if not api_key:
            messagebox.showwarning("警告", "请输入 API Key")
            return

        self.api_key = api_key
        self.save_config()
        self.api_status_label.config(text="状态: 已配置", foreground="green")
        messagebox.showinfo("成功", "API Key 已保存")
        self.log_message("API Key 配置成功")

    def set_proxy(self):
        """设置代理"""
        proxy_input = self.proxy_entry.get().strip()

        if not proxy_input:
            # 清除代理
            self.proxy_address = ""
            self.proxy_enabled = False
            self.proxies = {}
            self.proxy_enabled_var.set(False)
            self.proxy_status_label.config(text="代理: 未设置", foreground="gray")
            self.save_config()
            self.log_message("代理已清除")
            messagebox.showinfo("成功", "代理已清除")
            return

        # 保存代理地址（去掉http://前缀存储）
        display_proxy = proxy_input.replace("http://", "").replace("https://", "")
        self.proxy_address = display_proxy

        # 确保格式正确
        if not proxy_input.startswith("http://") and not proxy_input.startswith("https://"):
            proxy_url = f"http://{proxy_input}"
        else:
            proxy_url = proxy_input

        # 根据启用状态决定是否真正使用代理
        self.proxy_enabled = self.proxy_enabled_var.get()
        if self.proxy_enabled:
            self.proxies = {
                "http": proxy_url,
                "https": proxy_url
            }
            status_suffix = "(已启用)"
        else:
            self.proxies = {}
            status_suffix = "(已禁用)"

        self.proxy_status_label.config(text=f"代理: {display_proxy} {status_suffix}",
                                        foreground="green" if self.proxy_enabled else "orange")
        self.save_config()
        self.log_message(f"代理已设置: {display_proxy} {status_suffix}")
        messagebox.showinfo("成功", f"代理已设置为: {display_proxy} {status_suffix}")

    def toggle_proxy(self):
        """切换代理启用状态"""
        proxy_input = self.proxy_entry.get().strip()

        if not proxy_input:
            self.proxy_enabled_var.set(False)
            self.proxy_enabled = False
            self.proxy_status_label.config(text="代理: 未设置", foreground="gray")
            self.save_config()
            return

        # 保存代理地址
        display_proxy = proxy_input.replace("http://", "").replace("https://", "")
        self.proxy_address = display_proxy

        # 确保格式正确
        if not proxy_input.startswith("http://") and not proxy_input.startswith("https://"):
            proxy_url = f"http://{proxy_input}"
        else:
            proxy_url = proxy_input

        self.proxy_enabled = self.proxy_enabled_var.get()

        if self.proxy_enabled:
            # 启用代理
            self.proxies = {
                "http": proxy_url,
                "https": proxy_url
            }
            self.proxy_status_label.config(text=f"代理: {display_proxy} (已启用)", foreground="green")
            self.log_message(f"代理已启用: {display_proxy}")
        else:
            # 禁用代理
            self.proxies = {}
            self.proxy_status_label.config(text=f"代理: {display_proxy} (已禁用)", foreground="orange")
            self.log_message(f"代理已禁用: {display_proxy}")

        # 保存配置
        self.save_config()

    def log_message(self, message):
        """添加日志信息"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}\n"
        self.log_text.insert(tk.END, log_entry)
        self.log_text.see(tk.END)

    def toggle_convert_options(self):
        """切换格式转换选项的启用状态"""
        if self.auto_convert_var.get():
            self.convert_format_combo.config(state="readonly")
            self.convert_quad_check.config(state=tk.NORMAL)
            self.convert_flatten_check.config(state=tk.NORMAL)
            self.convert_pivot_check.config(state=tk.NORMAL)
        else:
            self.convert_format_combo.config(state="disabled")
            self.convert_quad_check.config(state=tk.DISABLED)
            self.convert_flatten_check.config(state=tk.DISABLED)
            self.convert_pivot_check.config(state=tk.DISABLED)

    def toggle_sts_mode(self):
        """切换STS上传模式"""
        if self.sts_upload_var.get():
            if BOTO3_AVAILABLE:
                self.sts_status_label.config(text="已启用", foreground="green")
                self.log_message("STS上传模式已启用")
            else:
                self.sts_upload_var.set(False)
                self.sts_status_label.config(text="不可用(需安装boto3)", foreground="red")
                messagebox.showwarning("警告", "需要安装boto3才能使用STS上传模式\n请运行: pip install boto3")
        else:
            self.sts_status_label.config(text="已禁用(使用旧模式)", foreground="orange")
            self.log_message("STS上传模式已禁用，使用旧上传模式")

    # ========== 图片处理 ==========
    def select_image(self):
        """选择图片"""
        file_path = filedialog.askopenfilename(
            title="选择输入图片",
            filetypes=[
                ("图像文件", "*.png *.jpg *.jpeg *.webp"),
                ("所有文件", "*.*")
            ]
        )

        if not file_path:
            return

        try:
            # 读取数据
            with open(file_path, 'rb') as f:
                self.current_image_data = f.read()

            self.current_image_path = file_path

            # 显示预览
            self.display_image_preview(self.current_image_data)

            # 更新信息
            file_name = os.path.basename(file_path)
            file_size = len(self.current_image_data) / 1024  # KB
            self.image_info_label.config(
                text=f"已选择: {file_name} ({file_size:.1f} KB)",
                foreground="green"
            )

            # 启用上传按钮
            self.upload_btn.config(state=tk.NORMAL)

            self.log_message(f"已选择图片: {file_name}")

        except Exception as e:
            messagebox.showerror("错误", f"读取图片失败:\n{str(e)}")
            self.log_message(f"错误: 读取图片失败 - {str(e)}")

    def display_image_preview(self, image_data):
        """显示图片预览"""
        try:
            # 删除默认提示文字
            self.preview_canvas.delete("placeholder")

            # 加载图像
            image = Image.open(io.BytesIO(image_data))

            # 获取画布尺寸
            canvas_width = self.preview_canvas.winfo_width()
            canvas_height = self.preview_canvas.winfo_height()

            if canvas_width <= 1:
                canvas_width = 400
            if canvas_height <= 1:
                canvas_height = 400

            # 计算缩放比例
            img_width, img_height = image.size
            scale = min(canvas_width / img_width, canvas_height / img_height) * 0.9

            new_width = int(img_width * scale)
            new_height = int(img_height * scale)

            # 缩放图像
            image_resized = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

            # 转换为 PhotoImage
            self.preview_photo = ImageTk.PhotoImage(image_resized)

            # 在画布中间显示
            self.preview_canvas.delete("all")
            self.preview_canvas.create_image(
                canvas_width // 2,
                canvas_height // 2,
                image=self.preview_photo,
                anchor=tk.CENTER
            )

        except Exception as e:
            self.log_message(f"错误: 显示预览失败 - {str(e)}")

    def upload_image(self):
        """上传图片到 Tripo3D"""
        if not self.api_key:
            messagebox.showwarning("警告", "请先设置 API Key")
            return

        if not self.current_image_data:
            messagebox.showwarning("警告", "请先选择图片")
            return

        self.log_message("开始上传图片到 Tripo3D...")
        self.upload_status_label.config(text="上传中...", foreground="blue")
        self.upload_btn.config(state=tk.DISABLED)

        # 在后台线程上传
        threading.Thread(target=self._upload_image_thread, daemon=True).start()

    def _upload_image_thread(self):
        """上传图片的后台线程"""
        try:
            # 根据STS模式选择上传方式
            if self.sts_upload_var.get() and BOTO3_AVAILABLE:
                self._upload_image_sts_mode()
            else:
                self._upload_image_legacy_mode()

        except Exception as e:
            self.root.after(0, lambda: self.upload_status_label.config(
                text="上传失败",
                foreground="red"
            ))
            self.root.after(0, lambda: messagebox.showerror("错误", f"上传失败:\n{str(e)}"))
            self.log_message(f"错误: 上传失败 - {str(e)}")
        finally:
            self.root.after(0, lambda: self.upload_btn.config(state=tk.NORMAL))

    def _upload_image_legacy_mode(self):
        """旧的上传方式（直接上传到/upload/sts）"""
        self.log_message("使用旧模式上传...")

        url = f"{self.api_base_url}/upload/sts"
        headers = {
            "Authorization": f"Bearer {self.api_key}"
        }

        # 准备文件数据
        file_name = os.path.basename(self.current_image_path)
        files = {
            'file': (file_name, self.current_image_data, 'image/jpeg')
        }

        # 发送请求
        response = requests.post(url, headers=headers, files=files, timeout=120, proxies=self.proxies)
        response_data = response.json()

        if response.status_code == 200 and response_data.get("code") == 0:
            self.current_image_token = response_data["data"]["image_token"]
            self.is_sts_upload = False  # 标记为非STS模式
            self.current_image_bucket = None
            self.current_image_key = None

            self.root.after(0, lambda: self.upload_status_label.config(
                text=f"上传成功! Token: {self.current_image_token[:20]}...",
                foreground="green"
            ))
            self.root.after(0, lambda: self.generate_btn.config(state=tk.NORMAL))
            self.log_message(f"图片上传成功, Token: {self.current_image_token}")
        else:
            error_msg = response_data.get("message", "未知错误")
            raise Exception(f"上传失败: {error_msg}")

    def _upload_image_sts_mode(self):
        """STS模式上传（两步上传到S3）"""
        self.log_message("使用STS模式上传...")

        file_name = os.path.basename(self.current_image_path)
        file_ext = os.path.splitext(file_name)[1].lower().replace('.', '')

        # 映射文件扩展名到API支持的格式
        format_map = {
            'jpg': 'jpeg',
            'jpeg': 'jpeg',
            'png': 'png',
            'webp': 'webp'
        }
        image_format = format_map.get(file_ext, 'jpeg')

        self.log_message(f"图片: {file_name} (格式: {image_format}, 大小: {len(self.current_image_data)} bytes)")

        # 第一步：获取STS Token
        self.log_message("第1步: 获取STS上传凭证...")
        token_url = f"{self.api_base_url}/upload/sts/token"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        token_data = {
            "format": image_format
        }

        response = requests.post(token_url, headers=headers, json=token_data, timeout=30, proxies=self.proxies)
        response_data = response.json()

        if response.status_code != 200 or response_data.get("code") != 0:
            error_msg = response_data.get("message", "获取上传凭证失败")
            raise Exception(f"获取STS Token失败: {error_msg}")

        sts_data = response_data["data"]
        resource_uri = sts_data["resource_uri"]
        resource_bucket = sts_data["resource_bucket"]
        session_token = sts_data["session_token"]
        sts_ak = sts_data["sts_ak"]
        sts_sk = sts_data["sts_sk"]

        self.log_message(f"获取STS凭证成功")

        # 第二步：使用boto3上传到S3
        self.log_message("第2步: 上传图片到S3...")
        s3_client = boto3.client(
            's3',
            aws_access_key_id=sts_ak,
            aws_secret_access_key=sts_sk,
            aws_session_token=session_token,
            region_name='us-west-2',
            config=Config(
                signature_version='s3v4',
                s3={'addressing_style': 'virtual'}
            )
        )

        # 确定Content-Type
        content_type_map = {
            'jpeg': 'image/jpeg',
            'png': 'image/png',
            'webp': 'image/webp'
        }
        content_type = content_type_map.get(image_format, 'image/jpeg')

        # 上传到S3
        response = s3_client.put_object(
            Bucket=resource_bucket,
            Key=resource_uri,
            Body=self.current_image_data,
            ContentType=content_type,
            ContentLength=len(self.current_image_data)
        )

        # 验证上传成功
        if response.get('ResponseMetadata', {}).get('HTTPStatusCode') != 200:
            raise Exception(f"S3上传失败: {response}")

        self.log_message(f"S3上传成功 (Content-Type: {content_type})")

        # 保存STS上传信息（使用object方式）
        self.current_image_bucket = resource_bucket
        self.current_image_key = resource_uri
        self.is_sts_upload = True
        self.current_image_token = None  # STS模式不使用token

        self.root.after(0, lambda: self.upload_status_label.config(
            text=f"上传成功! Key: {resource_uri[:30]}...",
            foreground="green"
        ))
        self.root.after(0, lambda: self.generate_btn.config(state=tk.NORMAL))
        self.log_message(f"图片上传成功(STS), Bucket: {resource_bucket}, Key: {resource_uri}")

    # ========== 3D模型生成 ==========
    def generate_model(self):
        """生成3D模型"""
        if not self.api_key:
            messagebox.showwarning("警告", "请先设置 API Key")
            return

        mode = self.mode_var.get()

        # 根据模式验证输入
        if mode == "image_to_model":
            # 检查是否有有效的上传（STS模式或token模式）
            if not self.is_sts_upload and not self.current_image_token:
                messagebox.showwarning("警告", "请先上传图片")
                return
            if self.is_sts_upload and (not self.current_image_bucket or not self.current_image_key):
                messagebox.showwarning("警告", "请先上传图片")
                return

        if mode == "text_to_model":
            prompt = self.prompt_text.get("1.0", tk.END).strip()
            if not prompt:
                messagebox.showwarning("警告", "请输入提示词")
                return

        self.log_message(f"开始生成3D模型 (模式: {mode})...")
        # 输出代理信息到日志
        if self.proxies:
            proxy_addr = self.proxies.get("http", "").replace("http://", "")
            self.log_message(f"使用代理: {proxy_addr}")
        else:
            self.log_message("代理: 未使用")
        self.generate_btn.config(state=tk.DISABLED, text="生成中...")
        self.progress_bar.start(10)
        self.task_status_label.config(text="处理中...", foreground="blue")

        # 在后台线程生成
        threading.Thread(target=self._generate_model_thread, daemon=True).start()

    def _generate_model_thread(self):
        """生成3D模型的后台线程"""
        try:
            mode = self.mode_var.get()
            url = f"{self.api_base_url}/task"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            # 基础数据
            data = {}

            # 根据模式准备请求数据
            if mode == "image_to_model":
                # 根据上传模式选择不同的参数格式
                if self.is_sts_upload:
                    # STS模式：使用object参数
                    data = {
                        "type": "image_to_model",
                        "file": {
                            "type": "image",
                            "object": {
                                "bucket": self.current_image_bucket,
                                "key": self.current_image_key
                            }
                        }
                    }
                    self.log_message(f"使用STS object模式: bucket={self.current_image_bucket}, key={self.current_image_key[:30]}...")
                else:
                    # 旧模式：使用file_token参数
                    data = {
                        "type": "image_to_model",
                        "file": {
                            "type": "image",
                            "file_token": self.current_image_token
                        }
                    }
                    self.log_message(f"使用file_token模式: {self.current_image_token[:30]}...")
            elif mode == "text_to_model":
                prompt = self.prompt_text.get("1.0", tk.END).strip()
                negative_prompt = self.negative_prompt_entry.get().strip()
                data = {
                    "type": "text_to_model",
                    "prompt": prompt
                }
                if negative_prompt:
                    data["negative_prompt"] = negative_prompt
            else:
                raise Exception(f"不支持的模式: {mode}")

            # 添加模型版本
            model_version = self.model_version_var.get()
            data["model_version"] = model_version
            self.log_message(f"模型版本: {model_version}")

            # 纹理和PBR设置
            model_type = self.model_type_var.get()
            if model_type == "white_model":
                # 白膜：无纹理无PBR
                data["texture"] = False
                data["pbr"] = False
                self.log_message("模型类型: 白膜 (texture=false, pbr=false)")
            elif model_type == "textured":
                # 有纹理但无PBR
                data["texture"] = True
                data["pbr"] = False
                self.log_message("模型类型: 带纹理 (texture=true, pbr=false)")
            else:  # pbr
                # 完整PBR材质
                data["pbr"] = True
                # pbr=true时texture会被自动设为true
                self.log_message("模型类型: 带PBR (pbr=true)")

            # Quad Mesh选项（强制FBX格式）
            quad_enabled = self.quad_var.get()
            if quad_enabled:
                data["quad"] = True
                self.log_message("网格类型: Quad Mesh (输出格式将强制为FBX)")

            # 面数限制
            face_limit_str = self.face_limit_var.get().strip()
            if face_limit_str and face_limit_str.isdigit():
                face_limit = int(face_limit_str)
                data["face_limit"] = face_limit
                self.log_message(f"面数限制: {face_limit}")

            # Geometry Quality (仅v3.0+及P1)
            _no_geometry_quality = {"Turbo-v1.0-20250506", "v2.5-20250123", "v2.0-20240919", "v1.4-20240625"}
            if model_version not in _no_geometry_quality:
                geometry_quality = self.geometry_quality_var.get()
                if geometry_quality != "standard":
                    data["geometry_quality"] = geometry_quality
                    self.log_message(f"几何质量: {geometry_quality}")

            # Texture Alignment (仅v2.0+及P1)
            _no_texture_alignment = {"v1.4-20240625"}
            if model_version not in _no_texture_alignment and model_type != "white_model":
                texture_alignment = self.texture_alignment_var.get()
                if texture_alignment != "original_image":
                    data["texture_alignment"] = texture_alignment
                    self.log_message(f"纹理对齐: {texture_alignment}")

            # 自动缩放
            if self.auto_size_var.get():
                data["auto_size"] = True
                self.log_message("自动缩放: 已启用")

            # 打印完整请求数据用于调试
            self.log_message("=== 完整API请求数据 ===")
            self.log_message(json.dumps(data, indent=2, ensure_ascii=False))
            self.log_message("=== 请求数据结束 ===")

            # 发送请求
            response = requests.post(url, headers=headers, json=data, timeout=30, proxies=self.proxies)
            response_data = response.json()

            if response.status_code == 200 and response_data.get("code") == 0:
                self.current_task_id = response_data["data"]["task_id"]

                self.root.after(0, lambda: self.task_id_label.config(text=self.current_task_id, foreground="blue"))
                self.log_message(f"任务创建成功, ID: {self.current_task_id}")

                # 开始轮询任务状态
                self._poll_task_status()
            else:
                # 打印详细的错误响应
                self.log_message("=== 任务创建失败详细信息 ===")
                self.log_message(f"HTTP状态码: {response.status_code}")
                self.log_message(f"完整响应数据:")
                self.log_message(json.dumps(response_data, indent=2, ensure_ascii=False))
                self.log_message("=== 调试信息结束 ===")

                error_msg = response_data.get("message", "未知错误")
                error_code = response_data.get("code", "N/A")
                raise Exception(f"生成失败 (code: {error_code}): {error_msg}")

        except Exception as e:
            # 详细错误日志
            self.log_message("=== 生成模型异常详细信息 ===")
            self.log_message(f"异常类型: {type(e).__name__}")
            self.log_message(f"异常信息: {str(e)}")

            # 尝试打印traceback
            import traceback
            self.log_message("异常堆栈:")
            self.log_message(traceback.format_exc())
            self.log_message("=== 异常信息结束 ===")

            self.root.after(0, lambda: self.progress_bar.stop())
            self.root.after(0, lambda: self.task_status_label.config(text="失败", foreground="red"))
            self.root.after(0, lambda: messagebox.showerror("错误", f"生成失败:\n{str(e)}"))
            self.log_message(f"错误: 生成失败 - {str(e)}")
            self.root.after(0, lambda: self.generate_btn.config(state=tk.NORMAL, text="生成3D模型"))

    def _poll_task_status(self):
        """轮询任务状态"""
        try:
            url = f"{self.api_base_url}/task/{self.current_task_id}"
            headers = {
                "Authorization": f"Bearer {self.api_key}"
            }

            response = requests.get(url, headers=headers, timeout=30, proxies=self.proxies)
            response_data = response.json()

            if response.status_code == 200 and response_data.get("code") == 0:
                task_data = response_data["data"]
                status = task_data["status"]
                progress = task_data.get("progress", 0)
                task_type = task_data.get("type", "")

                self.current_task_status = status

                # 更新UI
                self.root.after(0, lambda: self.task_status_label.config(
                    text=status,
                    foreground="blue" if status == "running" else "green" if status == "success" else "red"
                ))
                self.root.after(0, lambda: self.progress_label.config(text=f"{progress}%"))

                self.log_message(f"任务状态: {status} ({progress}%)")

                if status == "success":
                    # 任务完成
                    self.root.after(0, lambda: self.progress_bar.stop())
                    self.root.after(0, lambda: self.generate_btn.config(state=tk.NORMAL, text="生成3D模型"))

                    # 获取项目名称
                    project_name = os.path.basename(self.current_workdir) if self.current_workdir else "未命名"

                    # 保存任务信息到历史（包含生成设置和项目名称）
                    task_info = {
                        "task_id": self.current_task_id,
                        "timestamp": datetime.now().isoformat(),
                        "status": status,
                        "output": task_data.get("output", {}),
                        "type": task_type,
                        "mode": self.mode_var.get() if task_type not in ["convert_model", "highpoly_to_lowpoly"] else ("convert" if task_type == "convert_model" else "lowpoly"),
                        "quad_enabled": self.quad_var.get() if task_type not in ["convert_model", "highpoly_to_lowpoly"] else False,
                        "model_type": self.model_type_var.get() if task_type not in ["convert_model", "highpoly_to_lowpoly"] else "lowpoly",
                        "model_version": self.model_version_var.get() if task_type not in ["convert_model", "highpoly_to_lowpoly"] else "",
                        "project_name": project_name  # 添加项目名称
                    }
                    # 如果是转换任务，保存转换格式信息
                    if task_type == "convert_model" and hasattr(self, 'current_convert_format'):
                        task_info["converted_format"] = self.current_convert_format

                    self.task_history.insert(0, task_info)
                    self.save_history()
                    self.refresh_history()

                    # 调试：打印完整的 output 结构
                    self.log_message("=== 调试信息：API 返回的完整数据结构 ===")
                    self.log_message(json.dumps(task_data.get("output", {}), indent=2, ensure_ascii=False))
                    self.log_message("=== 调试信息结束 ===")

                    # 判断是否需要自动转换格式
                    if task_type != "convert_model" and self.auto_convert_var.get():
                        self.log_message("检测到自动转换选项已启用，开始格式转换...")
                        # 在后台线程中执行格式转换
                        threading.Thread(target=self._convert_model_thread,
                                       args=(self.current_task_id,),
                                       daemon=True).start()
                    else:
                        self.log_message("任务完成! 可以下载模型了")
                        messagebox.showinfo("成功", "3D模型生成成功!\n可以从历史记录中下载")

                elif status == "failed":
                    # 任务失败
                    self.root.after(0, lambda: self.progress_bar.stop())
                    self.root.after(0, lambda: self.generate_btn.config(state=tk.NORMAL, text="生成3D模型"))

                    # 详细错误调试信息
                    self.log_message("=== 任务失败详细信息 ===")
                    self.log_message(f"完整API响应数据:")
                    self.log_message(json.dumps(response_data, indent=2, ensure_ascii=False))
                    self.log_message("=== 任务数据详情 ===")
                    self.log_message(json.dumps(task_data, indent=2, ensure_ascii=False))
                    self.log_message("=== 调试信息结束 ===")

                    # 提取错误信息
                    error_msg = task_data.get('error', '未知错误')
                    error_message = task_data.get('error_message', '')
                    failure_reason = task_data.get('failure_reason', '')

                    # 组合所有可能的错误信息
                    full_error = f"任务失败:\n错误: {error_msg}"
                    if error_message:
                        full_error += f"\n详细信息: {error_message}"
                    if failure_reason:
                        full_error += f"\n失败原因: {failure_reason}"

                    self.log_message(full_error)
                    messagebox.showerror("失败", full_error)

                else:
                    # 继续轮询
                    threading.Timer(3.0, self._poll_task_status).start()
            else:
                # 查询状态API返回错误
                self.log_message("=== 查询任务状态失败详细信息 ===")
                self.log_message(f"HTTP状态码: {response.status_code}")
                self.log_message(f"完整响应数据:")
                self.log_message(json.dumps(response_data, indent=2, ensure_ascii=False))
                self.log_message("=== 调试信息结束 ===")

                error_msg = response_data.get('message', '未知错误')
                error_code = response_data.get('code', 'N/A')
                raise Exception(f"查询状态失败 (code: {error_code}): {error_msg}")

        except Exception as e:
            self.log_message(f"错误: 查询状态异常 - {str(e)}")
            # 继续轮询
            threading.Timer(5.0, self._poll_task_status).start()

    def _convert_model_thread(self, original_task_id):
        """格式转换的后台线程"""
        try:
            convert_format = self.convert_format_var.get()
            self.log_message(f"开始转换模型格式到: {convert_format}")

            url = f"{self.api_base_url}/task"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            # 准备转换请求数据
            data = {
                "type": "convert_model",
                "format": convert_format,
                "original_model_task_id": original_task_id
            }

            # 添加可选参数
            if self.convert_quad_var.get():
                data["quad"] = True
                self.log_message("转换选项: 启用Quad重拓扑")

            if self.convert_flatten_var.get():
                data["flatten_bottom"] = True
                self.log_message("转换选项: 启用底部平整化")

            if self.convert_pivot_var.get():
                data["pivot_to_center_bottom"] = True
                self.log_message("转换选项: 启用中心底部枢轴")

            # 打印完整请求数据用于调试
            self.log_message("=== 格式转换API请求数据 ===")
            self.log_message(json.dumps(data, indent=2, ensure_ascii=False))
            self.log_message("=== 请求数据结束 ===")

            # 发送转换请求
            response = requests.post(url, headers=headers, json=data, timeout=30, proxies=self.proxies)
            response_data = response.json()

            if response.status_code == 200 and response_data.get("code") == 0:
                conversion_task_id = response_data["data"]["task_id"]
                self.current_task_id = conversion_task_id

                # 保存转换格式信息，以便后续下载时使用
                self.current_convert_format = convert_format

                self.root.after(0, lambda: self.task_id_label.config(text=conversion_task_id, foreground="blue"))
                self.log_message(f"格式转换任务创建成功, ID: {conversion_task_id}")

                # 重启进度条
                self.root.after(0, lambda: self.progress_bar.start(10))
                self.root.after(0, lambda: self.task_status_label.config(text="转换中...", foreground="blue"))

                # 开始轮询转换任务状态
                self._poll_task_status()
            else:
                error_msg = response_data.get("message", "未知错误")
                raise Exception(f"格式转换失败: {error_msg}")

        except Exception as e:
            self.log_message(f"错误: 格式转换失败 - {str(e)}")
            self.root.after(0, lambda: messagebox.showerror("错误", f"格式转换失败:\n{str(e)}"))
            self.root.after(0, lambda: messagebox.showinfo("提示", "原始模型已生成成功\n可以从历史记录中下载"))

    # ========== 低模转换 ==========
    def convert_to_lowpoly(self):
        """将选中的任务转换为低模"""
        selected_indices = self.history_listbox.curselection()
        if not selected_indices:
            messagebox.showinfo("提示", "请先选中要转换的任务")
            return

        selected_index = selected_indices[0]
        task = self.task_history[selected_index]

        if task.get("status") != "success":
            messagebox.showwarning("警告", "该任务未成功完成,无法转换")
            return

        # 检查任务类型是否支持转换为低模
        task_type = task.get("type", "")
        supported_types = ["text_to_model", "image_to_model", "multiview_to_model",
                          "texture_model", "refine_model", "mesh_segmentation", "mesh_completion"]

        if task_type not in supported_types:
            messagebox.showwarning("警告", f"任务类型 '{task_type}' 不支持转换为低模\n支持的类型: {', '.join(supported_types)}")
            return

        original_task_id = task.get("task_id")

        # 显示低模转换选项对话框
        self.show_lowpoly_dialog(original_task_id)

    def show_lowpoly_dialog(self, original_task_id):
        """显示低模转换选项对话框"""
        dialog = tk.Toplevel(self.root)
        dialog.title("低模转换设置")
        dialog.geometry("500x450")
        dialog.resizable(False, False)

        # 使对话框模态
        dialog.transient(self.root)
        dialog.grab_set()

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 标题
        title_label = ttk.Label(main_frame, text="Smart LowPoly 转换选项",
                                font=("Arial", 12, "bold"))
        title_label.pack(pady=(0, 15))

        # 任务ID显示
        id_frame = ttk.Frame(main_frame)
        id_frame.pack(fill=tk.X, pady=5)
        ttk.Label(id_frame, text="原始任务ID:", font=("Arial", 9, "bold")).pack(side=tk.LEFT)
        ttk.Label(id_frame, text=original_task_id[:30]+"...", foreground="blue").pack(side=tk.LEFT, padx=5)

        ttk.Separator(main_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=15)

        # 配置区域
        config_frame = ttk.Frame(main_frame)
        config_frame.pack(fill=tk.BOTH, expand=True)

        row = 0

        # 模型版本
        ttk.Label(config_frame, text="模型版本:").grid(row=row, column=0, sticky=tk.W, pady=8)
        model_version_var = tk.StringVar(value="P-v1.0-20250506")
        ttk.Entry(config_frame, textvariable=model_version_var, width=25).grid(
            row=row, column=1, sticky=tk.EW, padx=5, pady=8)
        row += 1

        # Quad Mesh选项
        ttk.Label(config_frame, text="网格类型:").grid(row=row, column=0, sticky=tk.W, pady=8)
        quad_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(config_frame, text="使用Quad Mesh (四边形网格)",
                       variable=quad_var).grid(row=row, column=1, sticky=tk.W, padx=5, pady=8)
        row += 1

        # Face Limit
        ttk.Label(config_frame, text="面数限制:").grid(row=row, column=0, sticky=tk.W, pady=8)
        face_limit_frame = ttk.Frame(config_frame)
        face_limit_frame.grid(row=row, column=1, sticky=tk.W, padx=5, pady=8)
        face_limit_var = tk.StringVar(value="5000")
        ttk.Entry(face_limit_frame, textvariable=face_limit_var, width=10).pack(side=tk.LEFT)
        ttk.Label(face_limit_frame, text="(1000-16000)", foreground="gray").pack(side=tk.LEFT, padx=5)
        row += 1

        # Bake选项
        ttk.Label(config_frame, text="烘焙纹理:").grid(row=row, column=0, sticky=tk.W, pady=8)
        bake_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(config_frame, text="启用纹理烘焙",
                       variable=bake_var).grid(row=row, column=1, sticky=tk.W, padx=5, pady=8)
        row += 1

        # Part Names (可选，高级选项)
        ttk.Label(config_frame, text="部件名称:").grid(row=row, column=0, sticky=tk.W, pady=8)
        part_names_frame = ttk.Frame(config_frame)
        part_names_frame.grid(row=row, column=1, sticky=tk.EW, padx=5, pady=8)
        part_names_var = tk.StringVar(value="")
        part_names_entry = ttk.Entry(part_names_frame, textvariable=part_names_var)
        part_names_entry.pack(fill=tk.X)
        ttk.Label(config_frame, text="(可选，多个用逗号分隔)", foreground="gray").grid(
            row=row+1, column=1, sticky=tk.W, padx=5, pady=(0, 8))
        row += 2

        config_frame.columnconfigure(1, weight=1)

        ttk.Separator(main_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=15)

        # 按钮区域
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X)

        def on_convert():
            """执行转换"""
            # 获取配置
            model_version = model_version_var.get().strip()
            face_limit_str = face_limit_var.get().strip()
            part_names_str = part_names_var.get().strip()

            # 验证面数限制
            if face_limit_str:
                try:
                    face_limit = int(face_limit_str)
                    if face_limit < 1000 or face_limit > 16000:
                        messagebox.showwarning("警告", "面数限制必须在1000-16000之间")
                        return
                except ValueError:
                    messagebox.showwarning("警告", "面数限制必须是整数")
                    return
            else:
                face_limit = None

            # 处理part_names
            part_names = []
            if part_names_str:
                part_names = [name.strip() for name in part_names_str.split(",") if name.strip()]

            # 构建配置字典
            lowpoly_config = {
                "model_version": model_version if model_version else None,
                "quad": quad_var.get(),
                "face_limit": face_limit,
                "bake": bake_var.get(),
                "part_names": part_names if part_names else None
            }

            dialog.destroy()

            # 调用转换方法
            self._execute_lowpoly_conversion(original_task_id, lowpoly_config)

        def on_cancel():
            dialog.destroy()

        ttk.Button(btn_frame, text="开始转换", command=on_convert).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="取消", command=on_cancel).pack(side=tk.RIGHT)

        # 居中显示对话框
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (dialog.winfo_width() // 2)
        y = (dialog.winfo_screenheight() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")

    def _execute_lowpoly_conversion(self, original_task_id, lowpoly_config):
        """执行低模转换"""
        if not self.api_key:
            messagebox.showwarning("警告", "请先设置 API Key")
            return

        self.log_message(f"开始低模转换, 原始任务ID: {original_task_id}")
        self.progress_bar.start(10)
        self.task_status_label.config(text="低模转换中...", foreground="blue")

        # 在后台线程执行转换
        threading.Thread(target=self._lowpoly_conversion_thread,
                        args=(original_task_id, lowpoly_config),
                        daemon=True).start()

    def _lowpoly_conversion_thread(self, original_task_id, lowpoly_config):
        """低模转换的后台线程"""
        try:
            url = f"{self.api_base_url}/task"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            # 构建请求数据
            data = {
                "type": "highpoly_to_lowpoly",
                "original_model_task_id": original_task_id
            }

            # 添加可选参数
            if lowpoly_config.get("model_version"):
                data["model_version"] = lowpoly_config["model_version"]
                self.log_message(f"模型版本: {lowpoly_config['model_version']}")

            data["quad"] = lowpoly_config.get("quad", False)
            self.log_message(f"Quad Mesh: {data['quad']}")

            if lowpoly_config.get("face_limit"):
                data["face_limit"] = lowpoly_config["face_limit"]
                self.log_message(f"面数限制: {lowpoly_config['face_limit']}")

            data["bake"] = lowpoly_config.get("bake", True)
            self.log_message(f"烘焙纹理: {data['bake']}")

            if lowpoly_config.get("part_names"):
                data["part_names"] = lowpoly_config["part_names"]
                self.log_message(f"部件名称: {lowpoly_config['part_names']}")

            # 打印完整请求数据
            self.log_message("=== 低模转换API请求数据 ===")
            self.log_message(json.dumps(data, indent=2, ensure_ascii=False))
            self.log_message("=== 请求数据结束 ===")

            # 发送请求
            response = requests.post(url, headers=headers, json=data, timeout=30, proxies=self.proxies)
            response_data = response.json()

            if response.status_code == 200 and response_data.get("code") == 0:
                lowpoly_task_id = response_data["data"]["task_id"]
                self.current_task_id = lowpoly_task_id

                self.root.after(0, lambda: self.task_id_label.config(text=lowpoly_task_id, foreground="blue"))
                self.log_message(f"低模转换任务创建成功, ID: {lowpoly_task_id}")

                # 开始轮询任务状态
                self._poll_task_status()
            else:
                error_msg = response_data.get("message", "未知错误")
                raise Exception(f"低模转换失败: {error_msg}")

        except Exception as e:
            self.root.after(0, lambda: self.progress_bar.stop())
            self.root.after(0, lambda: self.task_status_label.config(text="失败", foreground="red"))
            self.log_message(f"错误: 低模转换失败 - {str(e)}")
            self.root.after(0, lambda: messagebox.showerror("错误", f"低模转换失败:\n{str(e)}"))

    # ========== 重拓扑功能 ==========
    def retopology_model(self):
        """将选中的任务进行重拓扑"""
        selected_indices = self.history_listbox.curselection()
        if not selected_indices:
            messagebox.showinfo("提示", "请先选中要重拓扑的任务")
            return

        selected_index = selected_indices[0]
        task = self.task_history[selected_index]

        if task.get("status") != "success":
            messagebox.showwarning("警告", "该任务未成功完成,无法重拓扑")
            return

        # 检查任务类型是否支持重拓扑
        task_type = task.get("type", "")
        supported_types = ["text_to_model", "image_to_model", "multiview_to_model",
                          "texture_model", "refine_model", "import_model",
                          "animate_rig", "animate_retarget", "convert_model"]

        if task_type not in supported_types:
            messagebox.showwarning("警告", f"任务类型 '{task_type}' 不支持重拓扑\n支持的类型: {', '.join(supported_types)}")
            return

        original_task_id = task.get("task_id")

        # 显示重拓扑配置对话框
        self.show_retopology_dialog(original_task_id)

    def show_retopology_dialog(self, original_task_id):
        """显示重拓扑配置对话框"""
        dialog = tk.Toplevel(self.root)
        dialog.title("重拓扑设置")
        dialog.geometry("500x500")
        dialog.resizable(False, False)

        # 使对话框模态
        dialog.transient(self.root)
        dialog.grab_set()

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 标题
        title_label = ttk.Label(main_frame, text="Quad 重拓扑选项",
                                font=("Arial", 12, "bold"))
        title_label.pack(pady=(0, 15))

        # 任务ID显示
        id_frame = ttk.Frame(main_frame)
        id_frame.pack(fill=tk.X, pady=5)
        ttk.Label(id_frame, text="原始任务ID:", font=("Arial", 9, "bold")).pack(side=tk.LEFT)
        ttk.Label(id_frame, text=original_task_id[:30]+"...", foreground="blue").pack(side=tk.LEFT, padx=5)

        ttk.Separator(main_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=15)

        # 配置区域
        config_frame = ttk.Frame(main_frame)
        config_frame.pack(fill=tk.BOTH, expand=True)

        row = 0

        # 输出格式
        ttk.Label(config_frame, text="输出格式:").grid(row=row, column=0, sticky=tk.W, pady=8)
        format_var = tk.StringVar(value="GLTF")
        format_combo = ttk.Combobox(config_frame, textvariable=format_var,
                                    values=["FBX", "GLTF", "OBJ", "USDZ", "STL", "3MF"],
                                    state="readonly", width=15)
        format_combo.grid(row=row, column=1, sticky=tk.W, padx=5, pady=8)
        ttk.Label(config_frame, text="(GLTF/STL会转为三角形)", foreground="gray").grid(
            row=row, column=2, sticky=tk.W, padx=5, pady=8)
        row += 1

        # 面数限制
        ttk.Label(config_frame, text="面数限制:").grid(row=row, column=0, sticky=tk.W, pady=8)
        face_limit_frame = ttk.Frame(config_frame)
        face_limit_frame.grid(row=row, column=1, columnspan=2, sticky=tk.W, padx=5, pady=8)
        face_limit_var = tk.StringVar(value="5000")
        ttk.Entry(face_limit_frame, textvariable=face_limit_var, width=10).pack(side=tk.LEFT)
        ttk.Label(face_limit_frame, text="(基于多边形数量)", foreground="gray").pack(side=tk.LEFT, padx=5)
        row += 1

        # 强制对称
        ttk.Label(config_frame, text="强制对称:").grid(row=row, column=0, sticky=tk.W, pady=8)
        force_symmetry_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(config_frame, text="启用对称重拓扑",
                       variable=force_symmetry_var).grid(row=row, column=1, sticky=tk.W, padx=5, pady=8)
        row += 1

        # 底部平整化
        ttk.Label(config_frame, text="底部平整化:").grid(row=row, column=0, sticky=tk.W, pady=8)
        flatten_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(config_frame, text="平整模型底部",
                       variable=flatten_var).grid(row=row, column=1, sticky=tk.W, padx=5, pady=8)
        row += 1

        # 中心底部枢轴
        ttk.Label(config_frame, text="枢轴点:").grid(row=row, column=0, sticky=tk.W, pady=8)
        pivot_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(config_frame, text="设置枢轴点到中心底部",
                       variable=pivot_var).grid(row=row, column=1, sticky=tk.W, padx=5, pady=8)
        row += 1

        # 纹理大小
        ttk.Label(config_frame, text="纹理大小:").grid(row=row, column=0, sticky=tk.W, pady=8)
        texture_frame = ttk.Frame(config_frame)
        texture_frame.grid(row=row, column=1, columnspan=2, sticky=tk.W, padx=5, pady=8)
        texture_size_var = tk.StringVar(value="")
        ttk.Entry(texture_frame, textvariable=texture_size_var, width=10).pack(side=tk.LEFT)
        ttk.Label(texture_frame, text="(留空使用默认值2048/4096)", foreground="gray").pack(side=tk.LEFT, padx=5)
        row += 1

        config_frame.columnconfigure(1, weight=1)

        # 提示信息
        ttk.Separator(main_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=15)
        tip_label = ttk.Label(
            main_frame,
            text="提示: Quad重拓扑会生成四边形网格，适合后续编辑。处理约需1分钟。",
            foreground="gray",
            font=("Arial", 9),
            wraplength=450
        )
        tip_label.pack(pady=5)

        # 按钮区域
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=(10, 0))

        def on_retopology():
            """执行重拓扑"""
            # 获取配置
            face_limit_str = face_limit_var.get().strip()
            texture_size_str = texture_size_var.get().strip()

            # 验证面数限制
            face_limit = None
            if face_limit_str:
                try:
                    face_limit = int(face_limit_str)
                    if face_limit < 500 or face_limit > 16000:
                        messagebox.showwarning("警告", "面数限制建议在500-16000之间", parent=dialog)
                        return
                except ValueError:
                    messagebox.showwarning("警告", "面数限制必须是整数", parent=dialog)
                    return

            # 验证纹理大小
            texture_size = None
            if texture_size_str:
                try:
                    texture_size = int(texture_size_str)
                    if texture_size < 256 or texture_size > 4096:
                        messagebox.showwarning("警告", "纹理大小建议在256-4096之间", parent=dialog)
                        return
                except ValueError:
                    messagebox.showwarning("警告", "纹理大小必须是整数", parent=dialog)
                    return

            # 构建配置字典
            retopo_config = {
                "format": format_var.get(),
                "face_limit": face_limit,
                "force_symmetry": force_symmetry_var.get(),
                "flatten_bottom": flatten_var.get(),
                "pivot_to_center_bottom": pivot_var.get(),
                "texture_size": texture_size
            }

            dialog.destroy()

            # 调用重拓扑方法
            self._execute_retopology(original_task_id, retopo_config)

        def on_cancel():
            dialog.destroy()

        ttk.Button(btn_frame, text="开始重拓扑", command=on_retopology).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="取消", command=on_cancel).pack(side=tk.RIGHT)

        # 居中显示对话框
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (dialog.winfo_width() // 2)
        y = (dialog.winfo_screenheight() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")

    def _execute_retopology(self, original_task_id, retopo_config):
        """执行重拓扑"""
        if not self.api_key:
            messagebox.showwarning("警告", "请先设置 API Key")
            return

        self.log_message(f"开始重拓扑, 原始任务ID: {original_task_id}")
        self.log_message(f"输出格式: {retopo_config['format']}, 面数限制: {retopo_config.get('face_limit', '默认')}")
        self.progress_bar.start(10)
        self.task_status_label.config(text="重拓扑中...", foreground="blue")

        # 标记当前为重拓扑任务
        self.current_is_retopology = True
        self.current_convert_format = retopo_config['format']

        # 在后台线程执行
        threading.Thread(target=self._retopology_thread,
                        args=(original_task_id, retopo_config),
                        daemon=True).start()

    def _retopology_thread(self, original_task_id, retopo_config):
        """重拓扑的后台线程"""
        try:
            url = f"{self.api_base_url}/task"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            # 构建请求数据
            data = {
                "type": "convert_model",
                "format": retopo_config["format"],
                "original_model_task_id": original_task_id,
                "quad": True  # 启用重拓扑
            }

            # 添加可选参数
            if retopo_config.get("face_limit"):
                data["face_limit"] = retopo_config["face_limit"]
                self.log_message(f"面数限制: {retopo_config['face_limit']}")

            if retopo_config.get("force_symmetry"):
                data["force_symmetry"] = True
                self.log_message("强制对称: 已启用")

            if retopo_config.get("flatten_bottom"):
                data["flatten_bottom"] = True
                self.log_message("底部平整化: 已启用")

            if retopo_config.get("pivot_to_center_bottom"):
                data["pivot_to_center_bottom"] = True
                self.log_message("中心底部枢轴: 已启用")

            if retopo_config.get("texture_size"):
                data["texture_size"] = retopo_config["texture_size"]
                self.log_message(f"纹理大小: {retopo_config['texture_size']}")

            # 打印完整请求数据
            self.log_message("=== 重拓扑API请求数据 ===")
            self.log_message(json.dumps(data, indent=2, ensure_ascii=False))
            self.log_message("=== 请求数据结束 ===")

            # 发送请求
            response = requests.post(url, headers=headers, json=data, timeout=30, proxies=self.proxies)
            response_data = response.json()

            if response.status_code == 200 and response_data.get("code") == 0:
                retopo_task_id = response_data["data"]["task_id"]
                self.current_task_id = retopo_task_id

                self.root.after(0, lambda: self.task_id_label.config(text=retopo_task_id, foreground="blue"))
                self.log_message(f"重拓扑任务创建成功, ID: {retopo_task_id}")

                # 开始轮询任务状态
                self._poll_task_status()
            else:
                # 打印详细错误
                self.log_message("=== 重拓扑任务创建失败 ===")
                self.log_message(f"HTTP状态码: {response.status_code}")
                self.log_message(json.dumps(response_data, indent=2, ensure_ascii=False))
                self.log_message("=== 调试信息结束 ===")

                error_msg = response_data.get("message", "未知错误")
                raise Exception(f"重拓扑失败: {error_msg}")

        except Exception as e:
            self.current_is_retopology = False
            self.root.after(0, lambda: self.progress_bar.stop())
            self.root.after(0, lambda: self.task_status_label.config(text="失败", foreground="red"))
            self.log_message(f"错误: 重拓扑失败 - {str(e)}")
            self.root.after(0, lambda: messagebox.showerror("错误", f"重拓扑失败:\n{str(e)}"))

    # ========== 历史管理 ==========
    def refresh_history(self):
        """刷新历史列表"""
        self.history_listbox.delete(0, tk.END)

        for task in self.task_history:
            task_id = task.get("task_id", "Unknown")[:12]
            timestamp = task.get("timestamp", "")[:19]
            status = task.get("status", "Unknown")
            mode = task.get("mode", "Unknown")
            project_name = task.get("project_name", "未命名")

            # 显示格式：[时间] 项目名 - 模式 - 任务ID (状态)
            display_text = f"[{timestamp}] {project_name} - {mode} - {task_id}... ({status})"
            self.history_listbox.insert(tk.END, display_text)

    def download_model_to_folder(self, folder_name, model_type_desc="高模"):
        """通用下载模型方法

        Args:
            folder_name: 目标文件夹名称（如 "02_HighPoly" 或 "03_LowPoly"）
            model_type_desc: 模型类型描述（如 "高模" 或 "低模"）
        """
        selected_indices = self.history_listbox.curselection()
        if not selected_indices:
            messagebox.showinfo("提示", "请先选中要下载的任务")
            return

        selected_index = selected_indices[0]
        task = self.task_history[selected_index]

        if task.get("status") != "success":
            messagebox.showwarning("警告", "该任务未成功完成,无法下载")
            return

        # 获取模型URL和格式
        output = task.get("output", {})
        task_type = task.get("type", "")

        # 打印调试信息
        self.log_message("=== 可用的下载字段 ===")
        self.log_message(json.dumps(output, indent=2, ensure_ascii=False))
        self.log_message("=== 调试信息结束 ===")

        # 根据API返回的字段确定模型URL和格式
        model_url = None
        file_extension = ".glb"
        model_type = "未知"

        # 如果是convert_model或highpoly_to_lowpoly任务，直接从model字段获取转换后的模型
        if task_type in ["convert_model", "highpoly_to_lowpoly"]:
            if "model" in output and output["model"]:
                model_url = output["model"]
                format_hint = task.get("converted_format", "").upper()

                # 低模转换任务的标识
                lowpoly_suffix = "(低模)" if task_type == "highpoly_to_lowpoly" else "(转换)"

                if format_hint == "FBX":
                    file_extension = ".fbx"
                    model_type = f"FBX模型{lowpoly_suffix}"
                elif format_hint == "USDZ":
                    file_extension = ".usdz"
                    model_type = f"USDZ模型{lowpoly_suffix}"
                elif format_hint == "OBJ":
                    file_extension = ".obj"
                    model_type = f"OBJ模型{lowpoly_suffix}"
                elif format_hint == "STL":
                    file_extension = ".stl"
                    model_type = f"STL模型{lowpoly_suffix}"
                elif format_hint == "3MF":
                    file_extension = ".3mf"
                    model_type = f"3MF模型{lowpoly_suffix}"
                elif format_hint == "GLTF":
                    file_extension = ".gltf"
                    model_type = f"GLTF模型{lowpoly_suffix}"
                else:
                    # 尝试从URL推断
                    if ".fbx" in model_url.lower():
                        file_extension = ".fbx"
                        model_type = f"FBX模型{lowpoly_suffix}"
                    elif ".usdz" in model_url.lower():
                        file_extension = ".usdz"
                        model_type = f"USDZ模型{lowpoly_suffix}"
                    elif ".obj" in model_url.lower():
                        file_extension = ".obj"
                        model_type = f"OBJ模型{lowpoly_suffix}"
                    elif ".stl" in model_url.lower():
                        file_extension = ".stl"
                        model_type = f"STL模型{lowpoly_suffix}"
                    elif ".3mf" in model_url.lower():
                        file_extension = ".3mf"
                        model_type = f"3MF模型{lowpoly_suffix}"
                    elif ".gltf" in model_url.lower():
                        file_extension = ".gltf"
                        model_type = f"GLTF模型{lowpoly_suffix}"
                    else:
                        file_extension = ".glb"
                        model_type = f"GLB模型{lowpoly_suffix}"
        # 原有逻辑：处理生成任务
        elif "model" in output and output["model"]:
            model_url = output["model"]
            # quad=true时API强制返回FBX
            if task.get("quad_enabled", False):
                file_extension = ".fbx"
                model_type = "FBX模型"
            else:
                file_extension = ".glb"
                model_type = "GLB模型"
        # 检查PBR模型
        elif "pbr_model" in output and output["pbr_model"]:
            model_url = output["pbr_model"]
            file_extension = ".glb"
            model_type = "PBR模型(GLB)"
        # 检查基础模型
        elif "base_model" in output and output["base_model"]:
            model_url = output["base_model"]
            file_extension = ".glb"
            model_type = "基础模型(GLB)"
        # 检查渲染图像（某些特殊情况）
        elif "rendered_image" in output and output["rendered_image"]:
            model_url = output["rendered_image"]
            file_extension = ".png"
            model_type = "渲染图像"

        if not model_url:
            self.log_message("错误: 未找到模型下载链接")
            messagebox.showwarning("警告", "未找到模型下载链接\n请检查任务是否成功完成")
            return

        self.log_message(f"找到{model_type}: {model_url[:80]}...")

        # 根据格式选择文件类型
        filetypes_map = {
            ".fbx": [("FBX 文件", "*.fbx"), ("所有文件", "*.*")],
            ".usdz": [("USDZ 文件", "*.usdz"), ("所有文件", "*.*")],
            ".obj": [("OBJ 文件", "*.obj"), ("所有文件", "*.*")],
            ".stl": [("STL 文件", "*.stl"), ("所有文件", "*.*")],
            ".3mf": [("3MF 文件", "*.3mf"), ("所有文件", "*.*")],
            ".gltf": [("GLTF 文件", "*.gltf"), ("所有文件", "*.*")],
            ".png": [("PNG 图像", "*.png"), ("所有文件", "*.*")],
            ".glb": [("GLB 文件", "*.glb"), ("所有文件", "*.*")]
        }
        filetypes = filetypes_map.get(file_extension, [("所有文件", "*.*")])

        # 如果设置了工作目录，自动保存到指定文件夹
        if self.current_workdir:
            target_folder = os.path.join(self.current_workdir, folder_name)

            # 确保目录存在
            if not os.path.exists(target_folder):
                try:
                    os.makedirs(target_folder)
                    self.log_message(f"创建目录: {target_folder}")
                except Exception as e:
                    messagebox.showerror("错误", f"创建目录失败:\n{str(e)}")
                    return

            # 优先使用历史记录中保存的项目名称，否则使用当前工作目录名称
            project_name = task.get("project_name", os.path.basename(self.current_workdir))

            # 生成文件名（使用项目名称 + 时间戳）
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{project_name}_{timestamp}{file_extension}"
            save_path = os.path.join(target_folder, filename)

            self.log_message(f"将{model_type_desc}保存到: {save_path}")
        else:
            # 没有工作目录时，使用文件对话框
            # 使用历史记录中的项目名称作为默认文件名
            project_name = task.get("project_name", "3d_model")
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            default_filename = f"{project_name}_{timestamp}{file_extension}"

            save_path = filedialog.asksaveasfilename(
                title=f"保存{model_type}",
                defaultextension=file_extension,
                filetypes=filetypes,
                initialfile=default_filename
            )

            if not save_path:
                return

        self.log_message(f"开始下载{model_type_desc}到: {save_path}")

        # 在后台线程下载
        threading.Thread(target=self._download_model_thread, args=(model_url, save_path), daemon=True).start()

    def download_highpoly_model(self):
        """下载高模到02_HighPoly文件夹"""
        self.download_model_to_folder("02_HighPoly", "高模")

    def download_lowpoly_model(self):
        """下载低模到03_LowPoly文件夹"""
        self.download_model_to_folder("03_LowPoly", "低模")

    def download_uv_model(self):
        """下载UV模到04_UV文件夹"""
        self.download_model_to_folder("04_UV", "UV模")

    def _download_model_thread(self, model_url, save_path):
        """下载模型的后台线程"""
        try:
            response = requests.get(model_url, timeout=60, proxies=self.proxies)

            if response.status_code == 200:
                with open(save_path, 'wb') as f:
                    f.write(response.content)

                self.log_message(f"模型下载成功: {save_path}")
                self.root.after(0, lambda: messagebox.showinfo("成功", f"模型已保存到:\n{save_path}"))
            else:
                raise Exception(f"下载失败: HTTP {response.status_code}")

        except Exception as e:
            self.log_message(f"错误: 下载失败 - {str(e)}")
            self.root.after(0, lambda: messagebox.showerror("错误", f"下载失败:\n{str(e)}"))

    def clear_history(self):
        """清空历史"""
        confirm = messagebox.askyesno("确认", "确定要清空所有历史记录吗?")
        if confirm:
            self.task_history = []
            self.save_history()
            self.refresh_history()
            self.log_message("历史记录已清空")

    # ========== 预设管理方法 ==========
    def get_current_preset_data(self):
        """获取当前所有设置数据"""
        # 获取当前提示词文本
        prompt = self.prompt_text.get("1.0", "end-1c").strip()
        if prompt == "a small cat":
            prompt = ""

        return {
            "mode": self.mode_var.get(),
            "model_version": self.model_version_var.get(),
            "prompt": prompt,
            "negative_prompt": self.negative_prompt_entry.get().strip(),
            "model_type": self.model_type_var.get(),
            "quad": self.quad_var.get(),
            "geometry_quality": self.geometry_quality_var.get(),
            "face_limit": self.face_limit_var.get().strip(),
            "texture_alignment": self.texture_alignment_var.get(),
            "auto_size": self.auto_size_var.get(),
            "auto_convert": self.auto_convert_var.get(),
            "convert_format": self.convert_format_var.get(),
            "convert_quad": self.convert_quad_var.get(),
            "convert_flatten": self.convert_flatten_var.get(),
            "convert_pivot": self.convert_pivot_var.get()
        }

    def apply_preset_data(self, preset_data):
        """应用预设数据到当前界面"""
        # 应用生成模式
        self.mode_var.set(preset_data.get("mode", "image_to_model"))

        # 应用模型版本
        self.model_version_var.set(preset_data.get("model_version", "v3.1-20260211"))

        # 应用提示词
        prompt = preset_data.get("prompt", "")
        self.prompt_text.delete("1.0", tk.END)
        if prompt:
            self.prompt_text.insert("1.0", prompt)
        else:
            self.prompt_text.insert("1.0", "a small cat")

        # 应用负面提示词
        self.negative_prompt_entry.delete(0, tk.END)
        negative_prompt = preset_data.get("negative_prompt", "")
        if negative_prompt:
            self.negative_prompt_entry.insert(0, negative_prompt)
        else:
            self.negative_prompt_entry.insert(0, "low quality, blurry")

        # 应用模型类型
        self.model_type_var.set(preset_data.get("model_type", "white_model"))

        # 应用Quad Mesh选项
        self.quad_var.set(preset_data.get("quad", True))

        # 应用几何质量
        self.geometry_quality_var.set(preset_data.get("geometry_quality", "standard"))

        # 应用面数限制
        self.face_limit_var.set(preset_data.get("face_limit", "10000"))

        # 应用纹理对齐
        self.texture_alignment_var.set(preset_data.get("texture_alignment", "original_image"))

        # 应用自动缩放
        self.auto_size_var.set(preset_data.get("auto_size", False))

        # 应用自动转换选项
        self.auto_convert_var.set(preset_data.get("auto_convert", False))
        self.convert_format_var.set(preset_data.get("convert_format", "GLTF"))
        self.convert_quad_var.set(preset_data.get("convert_quad", False))
        self.convert_flatten_var.set(preset_data.get("convert_flatten", False))
        self.convert_pivot_var.set(preset_data.get("convert_pivot", False))

        # 更新转换选项的启用状态
        self.toggle_convert_options()

    def load_presets(self):
        """加载所有预设"""
        if os.path.exists(self.presets_file):
            try:
                with open(self.presets_file, 'r', encoding='utf-8') as f:
                    self.presets = json.load(f)
            except Exception as e:
                print(f"加载预设失败: {e}")
                self.presets = {}
        else:
            self.presets = {}

    def save_presets(self):
        """保存所有预设到文件"""
        try:
            with open(self.presets_file, 'w', encoding='utf-8') as f:
                json.dump(self.presets, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存预设失败: {e}")

    def save_preset(self, preset_name):
        """保存当前设置为预设"""
        preset_data = self.get_current_preset_data()
        self.presets[preset_name] = preset_data
        self.save_presets()

    def load_preset(self, preset_name):
        """加载指定预设"""
        if preset_name in self.presets:
            preset_data = self.presets[preset_name]
            self.apply_preset_data(preset_data)
            return True
        return False

    def delete_preset(self, preset_name):
        """删除指定预设"""
        if preset_name in self.presets:
            del self.presets[preset_name]
            self.save_presets()
            return True
        return False

    def load_last_session(self):
        """加载上次会话设置"""
        if os.path.exists(self.last_session_file):
            try:
                with open(self.last_session_file, 'r', encoding='utf-8') as f:
                    session_data = json.load(f)
                    self.apply_preset_data(session_data)
                    print("已加载上次会话设置")
            except Exception as e:
                print(f"加载上次会话设置失败: {e}")

    def save_last_session(self):
        """保存当前设置为上次会话"""
        try:
            session_data = self.get_current_preset_data()
            with open(self.last_session_file, 'w', encoding='utf-8') as f:
                json.dump(session_data, f, ensure_ascii=False, indent=2)
            print("已保存当前会话设置")
        except Exception as e:
            print(f"保存会话设置失败: {e}")

    def on_closing(self):
        """窗口关闭时的处理"""
        # 自动保存当前设置
        self.save_last_session()
        # 关闭窗口
        self.root.destroy()

    def open_preset_manager(self):
        """打开预设管理窗口"""
        manager_window = tk.Toplevel(self.root)
        manager_window.title("预设管理")
        manager_window.geometry("600x500")
        manager_window.transient(self.root)
        manager_window.grab_set()

        # 标题
        title_frame = ttk.Frame(manager_window, padding=10)
        title_frame.pack(fill=tk.X)
        ttk.Label(title_frame, text="预设管理", font=("Arial", 12, "bold")).pack()

        # 说明
        info_frame = ttk.Frame(manager_window, padding=(10, 0))
        info_frame.pack(fill=tk.X)
        ttk.Label(
            info_frame,
            text="预设会保存所有生成参数：模式、提示词、模型类型、转换选项等（不包括工作目录）",
            foreground="gray",
            font=("Arial", 9),
            wraplength=550
        ).pack()

        # 保存当前预设区域
        save_frame = ttk.LabelFrame(manager_window, text="保存当前设置为预设", padding=10)
        save_frame.pack(fill=tk.X, padx=10, pady=10)

        input_frame = ttk.Frame(save_frame)
        input_frame.pack(fill=tk.X)

        ttk.Label(input_frame, text="预设名称:").pack(side=tk.LEFT)

        preset_name_entry = ttk.Entry(input_frame, width=30)
        preset_name_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)

        def save_current_preset():
            name = preset_name_entry.get().strip()
            if not name:
                messagebox.showwarning("警告", "请输入预设名称", parent=manager_window)
                return

            # 检查是否已存在
            if name in self.presets:
                if not messagebox.askyesno("确认覆盖", f"预设 '{name}' 已存在，是否覆盖？", parent=manager_window):
                    return

            self.save_preset(name)
            refresh_preset_list()
            preset_name_entry.delete(0, tk.END)
            messagebox.showinfo("成功", f"预设 '{name}' 已保存", parent=manager_window)

        ttk.Button(input_frame, text="保存", command=save_current_preset).pack(side=tk.LEFT, padx=5)
        preset_name_entry.bind("<Return>", lambda e: save_current_preset())

        # 预设列表区域
        list_frame = ttk.LabelFrame(manager_window, text="已保存的预设", padding=10)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # 列表框和滚动条
        listbox_frame = ttk.Frame(list_frame)
        listbox_frame.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(listbox_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        presets_listbox = tk.Listbox(
            listbox_frame,
            yscrollcommand=scrollbar.set,
            font=("Arial", 10),
            height=10
        )
        presets_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=presets_listbox.yview)

        def refresh_preset_list():
            """刷新预设列表显示"""
            presets_listbox.delete(0, tk.END)
            for preset_name in sorted(self.presets.keys()):
                presets_listbox.insert(tk.END, preset_name)

        refresh_preset_list()

        # 操作按钮
        btn_frame = ttk.Frame(list_frame)
        btn_frame.pack(fill=tk.X, pady=5)

        def load_selected_preset():
            """加载选中的预设"""
            selected_indices = presets_listbox.curselection()
            if not selected_indices:
                messagebox.showinfo("提示", "请先选中要加载的预设", parent=manager_window)
                return

            selected_index = selected_indices[0]
            preset_name = presets_listbox.get(selected_index)

            if self.load_preset(preset_name):
                messagebox.showinfo("成功", f"预设 '{preset_name}' 已加载", parent=manager_window)
                manager_window.destroy()
            else:
                messagebox.showerror("错误", f"加载预设失败", parent=manager_window)

        def delete_selected_preset():
            """删除选中的预设"""
            selected_indices = presets_listbox.curselection()
            if not selected_indices:
                messagebox.showinfo("提示", "请先选中要删除的预设", parent=manager_window)
                return

            selected_index = selected_indices[0]
            preset_name = presets_listbox.get(selected_index)

            if messagebox.askyesno("确认删除", f"确定要删除预设 '{preset_name}' 吗？", parent=manager_window):
                if self.delete_preset(preset_name):
                    refresh_preset_list()
                    messagebox.showinfo("成功", f"预设 '{preset_name}' 已删除", parent=manager_window)

        ttk.Button(btn_frame, text="加载选中预设", command=load_selected_preset).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="删除选中预设", command=delete_selected_preset).pack(side=tk.LEFT, padx=5)

        # 双击加载预设
        presets_listbox.bind("<Double-Button-1>", lambda e: load_selected_preset())

        # 关闭按钮
        close_btn = ttk.Button(manager_window, text="关闭", command=manager_window.destroy)
        close_btn.pack(pady=10)

    # ========== 工作目录管理 ==========
    def paste_workdir(self):
        """从剪贴板粘贴工作目录并自动设置"""
        try:
            # 获取剪贴板内容
            clipboard_content = self.root.clipboard_get().strip()

            if not clipboard_content:
                messagebox.showwarning("警告", "剪贴板为空")
                return

            # 检查是否是有效的目录
            if not os.path.isdir(clipboard_content):
                messagebox.showwarning("警告", f"剪贴板内容不是有效的目录:\n{clipboard_content}")
                return

            # 设置到输入框
            self.workdir_entry.delete(0, tk.END)
            self.workdir_entry.insert(0, clipboard_content)

            # 自动设置
            self.set_workdir()

        except tk.TclError:
            messagebox.showwarning("警告", "无法读取剪贴板内容")
        except Exception as e:
            messagebox.showerror("错误", f"粘贴失败:\n{str(e)}")

    def set_workdir(self):
        """设置工作目录并加载01_Concepts文件夹中的图片"""
        workdir = self.workdir_entry.get().strip()

        if not workdir:
            messagebox.showwarning("警告", "请输入工作目录")
            return

        if not os.path.isdir(workdir):
            messagebox.showwarning("警告", "输入的路径不是有效的目录")
            return

        # 如果已经有工作目录，先清除旧的图片
        if self.current_workdir:
            self.concept_images = []
            self.selected_concept_index = None

        # 设置当前工作目录
        self.current_workdir = workdir

        # 更新状态标签
        self.workdir_status_label.config(
            text=f"状态: {workdir}",
            foreground="green"
        )

        # 加载01_Concepts文件夹中的图片
        concepts_folder = os.path.join(workdir, "01_Concepts")
        if os.path.exists(concepts_folder):
            loaded_count = self.load_workdir_images(concepts_folder)
            self.log_message(f"从01_Concepts加载了 {loaded_count} 张图片")
            messagebox.showinfo(
                "成功",
                f"工作目录已设置:\n{workdir}\n\n从01_Concepts文件夹加载了 {loaded_count} 张图片"
            )
        else:
            self.log_message("未找到01_Concepts文件夹")
            messagebox.showinfo(
                "成功",
                f"工作目录已设置:\n{workdir}\n\n注意: 未找到01_Concepts文件夹"
            )

    def clear_workdir(self):
        """清除工作目录并移除图片"""
        if not self.current_workdir:
            messagebox.showinfo("提示", "当前没有设置工作目录")
            return

        confirm = messagebox.askyesno(
            "确认清除",
            f"确定要清除工作目录吗?\n{self.current_workdir}\n\n这将移除从工作目录加载的图片"
        )

        if not confirm:
            return

        # 清空工作目录相关变量
        self.concept_images = []
        self.selected_concept_index = None
        self.current_workdir = None

        # 更新UI
        self.workdir_entry.delete(0, tk.END)
        self.workdir_status_label.config(text="状态: 未设置", foreground="gray")

        # 刷新图像显示
        self.refresh_concepts_display()
        self.log_message("工作目录已清除")
        messagebox.showinfo("成功", "工作目录已清除")

    def load_workdir_images(self, concepts_folder):
        """加载工作目录01_Concepts文件夹中的图片"""
        loaded_count = 0
        image_extensions = ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp')

        # 清空之前的图片
        self.concept_images = []

        try:
            # 遍历文件夹中的所有图片文件
            for filename in os.listdir(concepts_folder):
                if filename.lower().endswith(image_extensions):
                    file_path = os.path.join(concepts_folder, filename)

                    try:
                        # 读取图像数据
                        with open(file_path, 'rb') as f:
                            img_data = f.read()

                        # 添加到列表
                        self.concept_images.append({
                            "path": file_path,
                            "data": img_data,
                            "thumbnail": None
                        })
                        loaded_count += 1

                    except Exception as e:
                        print(f"加载图片失败 {file_path}: {e}")

            # 刷新显示
            self.refresh_concepts_display()

        except Exception as e:
            print(f"加载工作目录图片失败: {e}")
            self.log_message(f"错误: 加载图片失败 - {str(e)}")

        return loaded_count

    def refresh_concepts_display(self):
        """刷新Concepts图片预览显示"""
        # 清空现有显示
        for widget in self.concepts_frame.winfo_children():
            widget.destroy()

        # 清空旧的PhotoImage引用
        self.photo_references.clear()

        if not self.concept_images:
            # 显示提示
            self.concepts_placeholder = ttk.Label(
                self.concepts_frame,
                text="设置工作目录后，01_Concepts中的图片将显示在这里",
                foreground="gray"
            )
            self.concepts_placeholder.pack(pady=20)
            return

        # 创建水平布局的缩略图
        for idx, img_ref in enumerate(self.concept_images):
            try:
                # 创建图片卡片Frame
                card_frame = ttk.Frame(self.concepts_frame, relief=tk.RAISED, borderwidth=2)
                card_frame.pack(side=tk.LEFT, padx=5, pady=5)

                # 创建缩略图
                img = Image.open(io.BytesIO(img_ref["data"]))
                img.thumbnail((100, 100), Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(img)

                # 保持PhotoImage对象的强引用
                self.photo_references.append(photo)
                img_ref["thumbnail"] = photo

                # 图像标签（作为按钮）
                img_label = tk.Label(card_frame, image=photo, cursor="hand2")
                img_label.pack(padx=3, pady=3)

                # 绑定点击事件
                img_label.bind("<Button-1>", lambda e, i=idx: self.select_concept_image(i))

                # 选中状态指示
                status_label = ttk.Label(
                    card_frame,
                    text="✓" if idx == self.selected_concept_index else "",
                    foreground="green",
                    font=("Arial", 10, "bold")
                )
                status_label.pack()

                # 如果选中，高亮边框
                if idx == self.selected_concept_index:
                    card_frame.config(relief=tk.SOLID, borderwidth=3)

            except Exception as e:
                ttk.Label(card_frame, text=f"加载失败", foreground="red").pack()
                print(f"显示图片失败 {img_ref.get('path', 'unknown')}: {e}")

        # 强制更新Canvas滚动区域
        self.concepts_frame.update_idletasks()
        self.concepts_canvas.configure(scrollregion=self.concepts_canvas.bbox("all"))

    def select_concept_image(self, index):
        """选择Concepts图片并加载为当前图片"""
        if index >= len(self.concept_images):
            return

        img_ref = self.concept_images[index]
        self.selected_concept_index = index

        # 加载图片数据
        self.current_image_path = img_ref["path"]
        self.current_image_data = img_ref["data"]

        # 显示预览
        self.display_image_preview(self.current_image_data)

        # 更新信息
        file_name = os.path.basename(img_ref["path"])
        file_size = len(img_ref["data"]) / 1024  # KB
        self.image_info_label.config(
            text=f"已选择: {file_name} ({file_size:.1f} KB)",
            foreground="green"
        )

        # 启用上传按钮
        self.upload_btn.config(state=tk.NORMAL)

        # 刷新显示以更新选中状态
        self.refresh_concepts_display()

        self.log_message(f"已选择图片: {file_name}")

    # ========== GLB转OBJ功能集成 ==========
    def convert_highpoly_to_obj(self):
        """转换高模GLB到OBJ格式"""
        self._convert_to_obj("02_HighPoly", "高模")

    def convert_lowpoly_to_obj(self):
        """转换低模GLB到OBJ格式"""
        self._convert_to_obj("03_LowPoly", "低模")

    def convert_uv_to_obj(self):
        """转换UV模GLB到OBJ格式"""
        self._convert_to_obj("04_UV", "UV模")

    def _convert_to_obj(self, folder_name, model_type_desc):
        """通用的GLB/GLTF/FBX转OBJ方法

        Args:
            folder_name: 要搜索的文件夹名称（如 "02_HighPoly" 或 "03_LowPoly"）
            model_type_desc: 模型类型描述（如 "高模" 或 "低模"）
        """
        # 检查是否设置了工作目录
        if not self.current_workdir:
            messagebox.showwarning("警告", "请先设置工作目录")
            return

        # 构建目标文件夹路径
        target_folder = os.path.join(self.current_workdir, folder_name)

        if not os.path.exists(target_folder):
            messagebox.showwarning("警告", f"未找到 {folder_name} 文件夹\n路径: {target_folder}")
            return

        # 搜索GLB、GLTF和FBX文件
        supported_extensions = ('.glb', '.gltf', '.fbx')
        model_files = []
        for file in os.listdir(target_folder):
            if file.lower().endswith(supported_extensions):
                model_files.append(os.path.join(target_folder, file))

        if not model_files:
            messagebox.showinfo("提示", f"{folder_name} 文件夹中未找到GLB/GLTF/FBX文件")
            return

        # 如果有多个文件，让用户选择
        selected_file = None
        if len(model_files) == 1:
            selected_file = model_files[0]
            self.log_message(f"找到1个模型文件: {os.path.basename(selected_file)}")
        else:
            # 显示选择对话框
            selected_file = self._show_file_selection_dialog(model_files, model_type_desc)
            if not selected_file:
                return

        # 调用GLB转换器
        self._launch_glb_converter(selected_file)

    def _show_file_selection_dialog(self, file_list, model_type_desc):
        """显示文件选择对话框

        Args:
            file_list: 文件路径列表
            model_type_desc: 模型类型描述

        Returns:
            选中的文件路径，如果取消则返回 None
        """
        dialog = tk.Toplevel(self.root)
        dialog.title(f"选择要转换的{model_type_desc}文件")
        dialog.geometry("600x400")
        dialog.transient(self.root)
        dialog.grab_set()

        # 说明
        ttk.Label(
            dialog,
            text=f"在当前文件夹中找到 {len(file_list)} 个模型文件，请选择要转换的文件：",
            padding=10
        ).pack(fill=tk.X)

        # 列表框
        list_frame = ttk.Frame(dialog)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        file_listbox = tk.Listbox(
            list_frame,
            yscrollcommand=scrollbar.set,
            font=("Courier", 10)
        )
        file_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=file_listbox.yview)

        # 填充文件列表
        for file_path in file_list:
            file_listbox.insert(tk.END, os.path.basename(file_path))

        # 默认选中第一个
        file_listbox.selection_set(0)

        selected_file = [None]  # 使用列表来存储结果（闭包）

        def on_confirm():
            selected_indices = file_listbox.curselection()
            if selected_indices:
                selected_index = selected_indices[0]
                selected_file[0] = file_list[selected_index]
            dialog.destroy()

        def on_cancel():
            dialog.destroy()

        # 按钮
        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(fill=tk.X, padx=10, pady=10)

        ttk.Button(btn_frame, text="确定", command=on_confirm).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="取消", command=on_cancel).pack(side=tk.RIGHT)

        # 双击确认
        file_listbox.bind("<Double-Button-1>", lambda e: on_confirm())

        # 等待对话框关闭
        dialog.wait_window()

        return selected_file[0]

    def _launch_glb_converter(self, glb_file_path):
        """启动GLB转换器

        Args:
            glb_file_path: GLB文件的完整路径
        """
        try:
            # 获取当前脚本所在目录
            current_dir = os.path.dirname(os.path.abspath(__file__))
            converter_script = os.path.join(current_dir, "04A_GLBConvertObj.py")

            if not os.path.exists(converter_script):
                messagebox.showerror("错误", f"未找到GLB转换器脚本:\n{converter_script}")
                return

            # 构建命令
            python_exe = sys.executable
            cmd = [python_exe, converter_script, "--file", glb_file_path, "--auto"]

            self.log_message(f"启动GLB转换器...")
            self.log_message(f"目标文件: {os.path.basename(glb_file_path)}")

            # 启动转换器（非阻塞）
            subprocess.Popen(cmd, cwd=current_dir)

            messagebox.showinfo(
                "成功",
                f"GLB转换器已启动\n\n文件: {os.path.basename(glb_file_path)}\n\n转换器将自动开始转换"
            )

        except Exception as e:
            self.log_message(f"启动GLB转换器失败: {str(e)}")
            messagebox.showerror("错误", f"启动GLB转换器失败:\n{str(e)}")


def main():
    """应用入口"""
    root = tk.Tk()
    app = Model3DGeneratorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
