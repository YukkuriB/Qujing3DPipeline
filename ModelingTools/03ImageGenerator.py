"""
AI Image Generator Tool
基于 OpenAI DALL-E 的图像生成工具
支持对话描述、TAG标签管理、图像预览和保存
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
from PIL import Image, ImageTk
import os
import json
import io
import base64
import requests
from datetime import datetime
from openai import OpenAI
import threading
import queue
import uuid


class ImageGeneratorApp:
    """AI 图像生成工具主类"""

    def __init__(self, root, workdir=None):
        self.root = root
        self.root.title("曲径 - 概念图生成")
        self.root.geometry("1600x1067")  # 高度+67px适应header

        # 设置窗口图标
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Assets", "QujingIcon.png")
        if os.path.exists(icon_path):
            icon_image = Image.open(icon_path)
            icon_photo = ImageTk.PhotoImage(icon_image)
            self.root.iconphoto(True, icon_photo)
            self._icon_photo = icon_photo  # 保持引用防止垃圾回收

        # OpenAI 客户端
        self.client = None
        self.api_key = ""
        self.api_base_url = ""
        self.model_name = "dall-e-3"  # 默认模型
        self.api_mode = "auto"  # API 模式: "auto"(自动), "chat"(/v1/chat/completions), "images"(/v1/images/generations)
        self.api_modes_list = ["auto", "chat", "images"]  # 可用 API 模式
        self.models_list = [
            "dall-e-3",
            "dall-e-2",
            # NanoBanana Pro 2.0 - 1K模型
            "gemini-3-pro-image-preview",
            "nano-banana-2",
            # NanoBanana Pro 2.0 - 2K模型
            "gemini-3-pro-image-preview-2k",
            "nano-banana-2-2k",
            # NanoBanana Pro 2.0 - 4K模型
            "gemini-3-pro-image-preview-4k",
            "gemini-3-pro-image-preview-hd",
            "nano-banana-2-4k",
            "nano-banana-2-hd"
        ]  # 可用模型列表

        # 数据存储
        self.config_file = "image_generator_config.json"
        self.tags_file = "image_generator_tags.json"
        self.tag_groups_file = "image_generator_tag_groups.json"
        self.image_refs_file = "image_generator_refs.json"  # 参考图像存储
        self.image_groups_file = "image_generator_image_groups.json"  # 图像组存储
        self.presets_file = "image_generator_presets.json"  # 预设存储
        self.last_session_file = "image_generator_last_session.json"  # 上次会话设置
        self.tags_list = []
        self.tag_groups = {}  # 标签组字典 {"组名": ["标签1", "标签2", ...]}
        self.selected_tags = []
        self.generated_image_url = None
        self.generated_image_data = None
        self.presets = {}  # 预设字典 {"预设名": {设置数据}}

        # 图像参考相关
        self.reference_images = []  # 存储参考图像 [{"path": "...", "data": bytes, "thumbnail": PhotoImage}, ...]
        self.selected_ref_indices = []  # 选中的参考图像索引
        self.image_groups = {}  # 图像组 {"组名": [{"path": "...", "data": bytes}, ...]}
        self.photo_references = []  # 保持 PhotoImage 对象的强引用，防止被垃圾回收
        self.references_folder = os.path.join(os.path.dirname(__file__), "references")  # 参考图存储文件夹
        os.makedirs(self.references_folder, exist_ok=True)  # 确保文件夹存在
        self.photoshop_path = ""  # Photoshop 程序路径

        # 工作目录管理
        self.current_workdir = None  # 当前工作目录（不持久化）
        self.workdir_temp_images = []  # 从工作目录加载的临时图像索引
        self.project_folders = ["01_Concepts", "02_HighPoly", "03_LowPoly", "04_UV", "05_Tex", "06_Archive"]

        # 任务队列系统
        self.task_queue = queue.Queue()  # 任务队列
        self.result_queue = queue.Queue()  # 结果队列（线程安全通信）
        self.tasks = {}  # 任务字典 {task_id: task_data}
        self.max_concurrent_tasks = 3  # 最大并发任务数
        self.active_tasks = 0  # 当前活动任务数
        self.task_lock = threading.Lock()  # 线程锁

        # 加载配置和标签
        self.load_config()
        self.load_tags()
        self.load_tag_groups()
        self.load_reference_images()
        self.load_image_groups()
        self.load_presets()  # 加载预设
        self.load_last_session()  # 加载上次会话设置

        # 创建界面
        self.setup_ui()

        # 启动任务处理系统
        self.start_task_workers()
        self.start_result_polling()

        # 绑定窗口关闭事件，退出时自动保存当前设置
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        # 如果传入了工作目录，延迟设置（等待UI完全初始化）
        if workdir:
            self.workdir_entry.insert(0, workdir)
            # 使用 after_idle 确保 UI 完全就绪后再加载
            self.root.after_idle(self._delayed_set_workdir)

    def setup_ui(self):
        """创建用户界面"""
        # Header栏 - 67px高，白底，贯通左右
        header_frame = tk.Frame(self.root, height=67, bg='white')
        header_frame.pack(fill=tk.X, side=tk.TOP)
        header_frame.pack_propagate(False)

        # 左侧：职能文字标签
        func_label = tk.Label(header_frame, text="概念图生成",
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

        # 主容器 - 垂直分割（上面是主界面，下面是任务列表）
        root_container = ttk.PanedWindow(self.root, orient=tk.VERTICAL)
        root_container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 上部：主界面容器
        main_container = ttk.PanedWindow(root_container, orient=tk.HORIZONTAL)
        root_container.add(main_container, weight=3)

        # 左侧面板：API配置 + 对话框 + TAG管理
        left_panel = ttk.Frame(main_container)
        main_container.add(left_panel, weight=1)

        # 中间面板：预览区
        middle_panel = ttk.Frame(main_container)
        main_container.add(middle_panel, weight=1)

        # 右侧面板：图像参考区
        right_panel = ttk.Frame(main_container)
        main_container.add(right_panel, weight=1)

        # ========== 左侧面板 ==========
        # 1. API Key 配置区域
        self.setup_api_section(left_panel)

        # 2. 工作目录配置区域
        self.setup_workdir_section(left_panel)

        # 3. 对话描述区域
        self.setup_chat_section(left_panel)

        # 3. TAG 管理区域
        self.setup_tag_section(left_panel)

        # 4. 生成按钮
        self.setup_generate_section(left_panel)

        # ========== 中间面板 ==========
        self.setup_preview_section(middle_panel)

        # ========== 右侧面板 ==========
        self.setup_reference_section(right_panel)

        # ========== 下部：任务列表面板 ==========
        task_panel = ttk.Frame(root_container)
        root_container.add(task_panel, weight=1)
        self.setup_task_list_section(task_panel)

    def setup_api_section(self, parent):
        """API Key 配置区域"""
        api_frame = ttk.LabelFrame(parent, text="OpenAI API 配置", padding=10)
        api_frame.pack(fill=tk.X, padx=5, pady=5)

        # API Base URL 配置
        ttk.Label(api_frame, text="API Base URL:").grid(row=0, column=0, sticky=tk.W, pady=5)

        self.api_base_url_entry = ttk.Entry(api_frame, width=40)
        self.api_base_url_entry.grid(row=0, column=1, sticky=tk.EW, padx=5)
        self.api_base_url_entry.insert(0, self.api_base_url)

        # API Key 配置
        ttk.Label(api_frame, text="API Key:").grid(row=1, column=0, sticky=tk.W, pady=5)

        self.api_key_entry = ttk.Entry(api_frame, width=40, show="*")
        self.api_key_entry.grid(row=1, column=1, sticky=tk.EW, padx=5)
        if self.api_key:
            self.api_key_entry.insert(0, self.api_key)

        ttk.Button(api_frame, text="设置", command=self.set_api_key).grid(row=1, column=2, padx=5)

        # 模型选择
        ttk.Label(api_frame, text="模型:").grid(row=2, column=0, sticky=tk.W, pady=5)

        self.model_var = tk.StringVar(value=self.model_name)
        self.model_combo = ttk.Combobox(api_frame, textvariable=self.model_var, values=self.models_list, state="readonly", width=37)
        self.model_combo.grid(row=2, column=1, sticky=tk.EW, padx=5)
        self.model_combo.bind("<<ComboboxSelected>>", lambda e: self.update_model())

        ttk.Button(api_frame, text="管理", command=self.open_model_manager).grid(row=2, column=2, padx=5)

        # API 模式选择
        ttk.Label(api_frame, text="API模式:").grid(row=3, column=0, sticky=tk.W, pady=5)

        self.api_mode_var = tk.StringVar(value=self.api_mode)
        self.api_mode_combo = ttk.Combobox(api_frame, textvariable=self.api_mode_var, values=self.api_modes_list, state="readonly", width=37)
        self.api_mode_combo.grid(row=3, column=1, sticky=tk.EW, padx=5)
        self.api_mode_combo.bind("<<ComboboxSelected>>", lambda e: self.update_api_mode())

        # API 模式说明
        api_mode_tip = ttk.Label(api_frame, text="auto=自动判断, chat=聊天接口, images=图像接口", foreground="gray", font=("Arial", 8))
        api_mode_tip.grid(row=3, column=2, padx=5)

        # 状态标签 - 根据是否有保存的配置显示不同状态
        if self.client:
            initial_status = "状态: 已连接 ✓"
            initial_color = "green"
        else:
            initial_status = "状态: 未连接"
            initial_color = "red"
        self.api_status_label = ttk.Label(api_frame, text=initial_status, foreground=initial_color)
        self.api_status_label.grid(row=4, column=0, columnspan=3, sticky=tk.W, pady=5)

        # Photoshop路径配置
        ttk.Label(api_frame, text="Photoshop:").grid(row=5, column=0, sticky=tk.W, pady=5)

        self.photoshop_entry = ttk.Entry(api_frame, width=40)
        self.photoshop_entry.grid(row=5, column=1, sticky=tk.EW, padx=5)
        if self.photoshop_path:
            self.photoshop_entry.insert(0, self.photoshop_path)

        ttk.Button(api_frame, text="设置", command=self.set_photoshop_path).grid(row=5, column=2, padx=5)

        # 预设管理按钮
        preset_btn_frame = ttk.Frame(api_frame)
        preset_btn_frame.grid(row=6, column=0, columnspan=3, sticky=tk.EW, pady=(10, 0))
        ttk.Button(preset_btn_frame, text="📋 预设管理", command=self.open_preset_manager).pack(fill=tk.X)

        api_frame.columnconfigure(1, weight=1)

    def setup_workdir_section(self, parent):
        """工作目录配置区域"""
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
            text="提示: 设置工作目录后，会自动加载01_Concepts文件夹中的图片作为参考图",
            foreground="gray",
            font=("Arial", 8),
            wraplength=400
        )
        tip_label.grid(row=2, column=0, columnspan=3, sticky=tk.W, pady=2)

        workdir_frame.columnconfigure(1, weight=1)

    def setup_chat_section(self, parent):
        """对话描述区域"""
        chat_frame = ttk.LabelFrame(parent, text="图像描述（用自然语言描述你想要生成的内容）", padding=10)
        chat_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 描述输入框
        self.description_text = scrolledtext.ScrolledText(
            chat_frame,
            height=8,
            wrap=tk.WORD,
            font=("Arial", 10)
        )
        self.description_text.pack(fill=tk.BOTH, expand=True, pady=5)
        self.description_text.insert(tk.END, "在这里输入图像描述...\n\n例如：一只可爱的橘色猫咪坐在窗台上看着外面的雪景")

    def setup_tag_section(self, parent):
        """TAG 标签管理区域"""
        tag_frame = ttk.LabelFrame(parent, text="关键词 TAG 管理", padding=10)
        tag_frame.pack(fill=tk.X, padx=5, pady=5)

        # 左右分栏布局
        paned_window = ttk.PanedWindow(tag_frame, orient=tk.HORIZONTAL)
        paned_window.pack(fill=tk.BOTH, expand=True)
        paned_window.configure(height=250)  # 增加高度以容纳所有内容

        # ========== 左侧：标签池 ==========
        left_frame = ttk.Frame(paned_window)
        paned_window.add(left_frame, weight=1)

        # 标签池标题
        ttk.Label(left_frame, text="标签池", font=("Arial", 10, "bold")).pack(pady=5)

        # TAG 输入和操作
        input_frame = ttk.Frame(left_frame)
        input_frame.pack(fill=tk.X, pady=5)

        ttk.Label(input_frame, text="新标签:").pack(side=tk.LEFT)

        self.new_tag_entry = ttk.Entry(input_frame, width=15)
        self.new_tag_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        self.new_tag_entry.bind("<Return>", lambda e: self.add_tag())

        ttk.Button(input_frame, text="添加", command=self.add_tag).pack(side=tk.LEFT, padx=2)
        ttk.Button(input_frame, text="删除", command=self.delete_selected_tags).pack(side=tk.LEFT, padx=2)

        # TAG 列表显示（支持多选）
        list_frame = ttk.Frame(left_frame)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.tags_listbox = tk.Listbox(
            list_frame,
            selectmode=tk.MULTIPLE,
            yscrollcommand=scrollbar.set,
            font=("Arial", 9),
            height=8
        )
        self.tags_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.tags_listbox.yview)

        # 绑定选择事件,自动应用选中的标签
        self.tags_listbox.bind("<<ListboxSelect>>", lambda e: self.apply_selected_tags())

        # 刷新 TAG 列表
        self.refresh_tags_list()

        # 已选中 TAG 显示区
        selected_frame = ttk.Frame(left_frame)
        selected_frame.pack(fill=tk.X, pady=5)

        ttk.Label(selected_frame, text="✓ 已选标签:", font=("Arial", 9, "bold")).pack(side=tk.LEFT)

        self.selected_tags_label = ttk.Label(
            selected_frame,
            text="无",
            foreground="blue",
            wraplength=250,
            font=("Arial", 9)
        )
        self.selected_tags_label.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)

        # ========== 右侧：标签组 ==========
        right_frame = ttk.Frame(paned_window)
        paned_window.add(right_frame, weight=1)

        # 标签组标题
        ttk.Label(right_frame, text="标签组", font=("Arial", 10, "bold")).pack(pady=5)

        # 标签组输入和操作
        group_input_frame = ttk.Frame(right_frame)
        group_input_frame.pack(fill=tk.X, pady=5)

        ttk.Label(group_input_frame, text="组名:").pack(side=tk.LEFT)

        self.tag_group_entry = ttk.Entry(group_input_frame, width=15)
        self.tag_group_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        self.tag_group_entry.bind("<Return>", lambda e: self.save_or_update_tag_group())

        ttk.Button(group_input_frame, text="保存", command=self.save_or_update_tag_group).pack(side=tk.LEFT, padx=2)
        ttk.Button(group_input_frame, text="删除", command=self.delete_tag_group).pack(side=tk.LEFT, padx=2)

        # 标签组列表显示
        group_list_frame = ttk.Frame(right_frame)
        group_list_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        group_scrollbar = ttk.Scrollbar(group_list_frame)
        group_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.tag_groups_listbox = tk.Listbox(
            group_list_frame,
            yscrollcommand=group_scrollbar.set,
            font=("Arial", 9)
        )
        self.tag_groups_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        group_scrollbar.config(command=self.tag_groups_listbox.yview)

        # 绑定选择事件
        self.tag_groups_listbox.bind("<<ListboxSelect>>", lambda e: self.apply_tag_group())

        # 刷新标签组列表
        self.refresh_tag_groups_list()

        # 提示信息
        tip_label = ttk.Label(
            right_frame,
            text="💡 选择标签后保存为组\n   选择组名自动应用标签",
            foreground="gray",
            font=("Arial", 8),
            justify=tk.LEFT
        )
        tip_label.pack(pady=5)

    def setup_generate_section(self, parent):
        """生成按钮区域"""
        gen_frame = ttk.Frame(parent, padding=10)
        gen_frame.pack(fill=tk.X, padx=5, pady=5)

        # 图像尺寸选择
        size_frame = ttk.Frame(gen_frame)
        size_frame.pack(fill=tk.X, pady=5)

        ttk.Label(size_frame, text="图像尺寸:").pack(side=tk.LEFT)

        self.size_var = tk.StringVar(value="1024x1024")
        sizes = ["1024x1024", "1024x1792", "1792x1024"]
        size_combo = ttk.Combobox(size_frame, textvariable=self.size_var, values=sizes, state="readonly", width=15)
        size_combo.pack(side=tk.LEFT, padx=5)

        # 生成按钮
        self.generate_btn = ttk.Button(
            gen_frame,
            text="🎨 生成图像",
            command=self.generate_image,
            style="Accent.TButton"
        )
        self.generate_btn.pack(fill=tk.X, pady=10)

    def setup_preview_section(self, parent):
        """预览区域"""
        preview_frame = ttk.LabelFrame(parent, text="图像预览", padding=10)
        preview_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 画布容器
        canvas_frame = ttk.Frame(preview_frame)
        canvas_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        self.preview_canvas = tk.Canvas(canvas_frame, bg="gray85", relief=tk.SUNKEN, bd=2)
        self.preview_canvas.pack(fill=tk.BOTH, expand=True)

        # 显示区域占位文字
        self.preview_canvas.create_text(
            400, 300,
            text="图像将显示在这里",
            font=("Arial", 14),
            fill="gray50",
            tags="placeholder"
        )

        # 操作按钮
        btn_frame = ttk.Frame(preview_frame)
        btn_frame.pack(fill=tk.X, pady=5)

        self.save_btn = ttk.Button(btn_frame, text="💾 保存图像", command=self.save_image, state=tk.DISABLED)
        self.save_btn.pack(side=tk.LEFT, padx=5)

        self.open_folder_btn = ttk.Button(btn_frame, text="📁 选择保存目录", command=self.choose_save_directory, state=tk.DISABLED)
        self.open_folder_btn.pack(side=tk.LEFT, padx=5)

        self.save_path_label = ttk.Label(btn_frame, text="保存路径: 未设置", foreground="gray")
        self.save_path_label.pack(side=tk.LEFT, padx=10)

        self.current_save_dir = None

    def setup_reference_section(self, parent):
        """图像参考区域"""
        ref_frame = ttk.LabelFrame(parent, text="图像参考库", padding=10)
        ref_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 操作按钮区
        btn_frame = ttk.Frame(ref_frame)
        btn_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Button(btn_frame, text="📁 导入图像", command=self.import_reference_images).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="➕ 添加生成图", command=self.add_generated_to_references).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="🗑️ 删除选中", command=self.delete_selected_references).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="🔄 清空", command=self.clear_references).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="📂 打开位置", command=self.open_references_folder).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="🔄 刷新", command=self.refresh_references_from_folder).pack(side=tk.LEFT, padx=2)

        # 参考图像列表（使用Canvas + Scrollbar实现图像网格）
        list_frame = ttk.LabelFrame(ref_frame, text="参考图像列表（多选发送给AI）", padding=5)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        # Canvas和滚动条
        canvas_container = ttk.Frame(list_frame)
        canvas_container.pack(fill=tk.BOTH, expand=True)

        self.ref_canvas = tk.Canvas(canvas_container, bg="white", highlightthickness=1)
        ref_scrollbar = ttk.Scrollbar(canvas_container, orient=tk.VERTICAL, command=self.ref_canvas.yview)
        self.ref_canvas.configure(yscrollcommand=ref_scrollbar.set)

        ref_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.ref_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # 创建Frame用于放置图像
        self.ref_images_frame = ttk.Frame(self.ref_canvas)
        self.ref_canvas_window = self.ref_canvas.create_window((0, 0), window=self.ref_images_frame, anchor=tk.NW)

        # 绑定Canvas大小变化
        self.ref_images_frame.bind("<Configure>", lambda e: self.ref_canvas.configure(scrollregion=self.ref_canvas.bbox("all")))
        self.ref_canvas.bind("<Configure>", self._on_ref_canvas_configure)

        # 已选中数量显示
        self.ref_selected_label = ttk.Label(list_frame, text="✓ 已选中: 0 张", foreground="blue", font=("Arial", 9, "bold"))
        self.ref_selected_label.pack(pady=5)

        # 图像组管理区
        group_frame = ttk.LabelFrame(ref_frame, text="图像组管理", padding=10)
        group_frame.pack(fill=tk.X, pady=5)

        # 组名输入
        group_input_frame = ttk.Frame(group_frame)
        group_input_frame.pack(fill=tk.X, pady=5)

        ttk.Label(group_input_frame, text="组名:").pack(side=tk.LEFT)
        self.image_group_entry = ttk.Entry(group_input_frame, width=15)
        self.image_group_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        self.image_group_entry.bind("<Return>", lambda e: self.save_image_group())

        ttk.Button(group_input_frame, text="保存组", command=self.save_image_group).pack(side=tk.LEFT, padx=2)
        ttk.Button(group_input_frame, text="删除组", command=self.delete_image_group).pack(side=tk.LEFT, padx=2)

        # 图像组列表
        group_list_frame = ttk.Frame(group_frame)
        group_list_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        group_scrollbar = ttk.Scrollbar(group_list_frame)
        group_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.image_groups_listbox = tk.Listbox(
            group_list_frame,
            yscrollcommand=group_scrollbar.set,
            font=("Arial", 9),
            height=6
        )
        self.image_groups_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        group_scrollbar.config(command=self.image_groups_listbox.yview)

        # 绑定双击事件加载图像组（单击只选中，不加载）
        self.image_groups_listbox.bind("<Double-Button-1>", lambda e: self.load_image_group())

        # 刷新图像组列表
        self.refresh_image_groups_list()

        # 提示信息
        tip_label = ttk.Label(
            group_frame,
            text="💡 选中图像后保存为组，双击组名加载",
            foreground="gray",
            font=("Arial", 8)
        )
        tip_label.pack(pady=2)

    def _on_ref_canvas_configure(self, event):
        """Canvas大小变化时调整内部Frame宽度"""
        self.ref_canvas.itemconfig(self.ref_canvas_window, width=event.width)

    def setup_task_list_section(self, parent):
        """任务列表区域"""
        task_frame = ttk.LabelFrame(parent, text="生成任务队列（后台运行，可同时提交多个）", padding=10)
        task_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 顶部控制栏
        control_frame = ttk.Frame(task_frame)
        control_frame.pack(fill=tk.X, pady=(0, 10))

        # 统计信息
        self.task_stats_label = ttk.Label(
            control_frame,
            text="活动任务: 0 | 排队中: 0 | 已完成: 0",
            font=("Arial", 9, "bold"),
            foreground="blue"
        )
        self.task_stats_label.pack(side=tk.LEFT, padx=5)

        # 清空按钮
        ttk.Button(control_frame, text="🗑️ 清空已完成", command=self.clear_completed_tasks).pack(side=tk.RIGHT, padx=2)
        ttk.Button(control_frame, text="🔄 刷新", command=self.refresh_task_list).pack(side=tk.RIGHT, padx=2)

        # 任务列表容器（使用Canvas实现水平滚动）
        list_container = ttk.Frame(task_frame)
        list_container.pack(fill=tk.BOTH, expand=True)

        # Canvas和滚动条
        self.task_canvas = tk.Canvas(list_container, height=180, bg="white", highlightthickness=1)
        task_h_scrollbar = ttk.Scrollbar(list_container, orient=tk.HORIZONTAL, command=self.task_canvas.xview)
        task_v_scrollbar = ttk.Scrollbar(list_container, orient=tk.VERTICAL, command=self.task_canvas.yview)
        self.task_canvas.configure(xscrollcommand=task_h_scrollbar.set, yscrollcommand=task_v_scrollbar.set)

        task_h_scrollbar.pack(side=tk.BOTTOM, fill=tk.X)
        task_v_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.task_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # 创建Frame用于放置任务卡片（水平排列）
        self.task_cards_frame = ttk.Frame(self.task_canvas)
        self.task_canvas_window = self.task_canvas.create_window((0, 0), window=self.task_cards_frame, anchor=tk.NW)

        # 绑定Canvas大小变化
        self.task_cards_frame.bind("<Configure>", lambda e: self.task_canvas.configure(scrollregion=self.task_canvas.bbox("all")))

    # ========== 配置管理方法 ==========
    def load_config(self):
        """加载配置文件"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.api_key = config.get("api_key", "")
                    self.api_base_url = config.get("api_base_url", "https://api.sydney-ai.com/v1")
                    self.model_name = config.get("model_name", "dall-e-3")
                    self.models_list = config.get("models_list", [
                        "dall-e-3",
                        "dall-e-2",
                        # NanoBanana Pro 2.0 - 1K模型
                        "gemini-3-pro-image-preview",
                        "nano-banana-2",
                        # NanoBanana Pro 2.0 - 2K模型
                        "gemini-3-pro-image-preview-2k",
                        "nano-banana-2-2k",
                        # NanoBanana Pro 2.0 - 4K模型
                        "gemini-3-pro-image-preview-4k",
                        "gemini-3-pro-image-preview-hd",
                        "nano-banana-2-4k",
                        "nano-banana-2-hd"
                    ])
                    self.api_mode = config.get("api_mode", "auto")
                    self.photoshop_path = config.get("photoshop_path", "")

                    # 如果有保存的配置，自动设置客户端
                    if self.api_key and self.api_base_url:
                        try:
                            # 统一使用 OpenAI Client（支持自定义 URL）
                            self.client = OpenAI(
                                api_key=self.api_key,
                                base_url=self.api_base_url
                            )
                        except Exception as e:
                            print(f"自动连接 API 失败: {e}")
            except Exception as e:
                print(f"加载配置失败: {e}")
                self.api_base_url = "https://api.sydney-ai.com/v1"
        else:
            # 默认配置
            self.api_base_url = "https://api.sydney-ai.com/v1"

    def save_config(self):
        """保存配置到文件"""
        try:
            config = {
                "api_key": self.api_key,
                "api_base_url": self.api_base_url,
                "model_name": self.model_name,
                "models_list": self.models_list,
                "api_mode": self.api_mode,
                "photoshop_path": self.photoshop_path
            }
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存配置失败: {e}")

    # ========== API 相关方法 ==========
    def set_api_key(self):
        """设置 API Key"""
        api_key = self.api_key_entry.get().strip()
        base_url = self.api_base_url_entry.get().strip()

        if not api_key:
            messagebox.showwarning("警告", "请输入 API Key")
            return

        if not base_url:
            messagebox.showwarning("警告", "请输入 API Base URL")
            return

        try:
            # 统一使用 OpenAI Client（转发服务通常都是 OpenAI 兼容格式）
            self.client = OpenAI(
                api_key=api_key,
                base_url=base_url
            )

            self.api_key = api_key
            self.api_base_url = base_url
            self.save_config()
            self.api_status_label.config(text="状态: 已连接 ✓", foreground="green")

            # 检测 API 类型用于提示
            is_gemini = "gemini" in base_url.lower() or "gemini" in self.model_name.lower()
            client_type = "Gemini (转发)" if is_gemini else "OpenAI"
            messagebox.showinfo("成功", f"{client_type} API 连接成功并已保存配置\nURL: {base_url}")
        except Exception as e:
            messagebox.showerror("错误", f"API 连接失败:\n{str(e)}")
            self.api_status_label.config(text="状态: 连接失败", foreground="red")

    def set_photoshop_path(self):
        """设置Photoshop路径"""
        ps_path = filedialog.askopenfilename(
            title="选择Photoshop可执行文件",
            filetypes=[
                ("可执行文件", "*.exe"),
                ("所有文件", "*.*")
            ]
        )

        if ps_path:
            self.photoshop_path = ps_path
            self.photoshop_entry.delete(0, tk.END)
            self.photoshop_entry.insert(0, ps_path)
            self.save_config()
            messagebox.showinfo("成功", "Photoshop路径已保存")

    def update_model(self):
        """更新模型选择"""
        self.model_name = self.model_var.get()
        # 保存配置
        self.save_config()
        print(f"模型已切换为: {self.model_name}")

    def update_api_mode(self):
        """更新 API 模式选择"""
        self.api_mode = self.api_mode_var.get()
        # 保存配置
        self.save_config()
        print(f"API 模式已切换为: {self.api_mode}")

    def refresh_model_combo(self):
        """刷新模型下拉框"""
        self.model_combo['values'] = self.models_list
        # 如果当前选择的模型不在列表中,选择第一个
        if self.model_name not in self.models_list and self.models_list:
            self.model_name = self.models_list[0]
            self.model_var.set(self.model_name)
            self.save_config()

    def open_model_manager(self):
        """打开模型管理窗口"""
        manager_window = tk.Toplevel(self.root)
        manager_window.title("模型管理")
        manager_window.geometry("500x400")
        manager_window.transient(self.root)
        manager_window.grab_set()

        # 标题
        title_frame = ttk.Frame(manager_window, padding=10)
        title_frame.pack(fill=tk.X)
        ttk.Label(title_frame, text="管理 AI 模型列表", font=("Arial", 12, "bold")).pack()

        # 添加模型区域
        add_frame = ttk.LabelFrame(manager_window, text="添加新模型", padding=10)
        add_frame.pack(fill=tk.X, padx=10, pady=5)

        input_frame = ttk.Frame(add_frame)
        input_frame.pack(fill=tk.X)

        ttk.Label(input_frame, text="模型名称:").pack(side=tk.LEFT)

        new_model_entry = ttk.Entry(input_frame, width=30)
        new_model_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)

        def add_model():
            model_name = new_model_entry.get().strip()
            if not model_name:
                messagebox.showwarning("警告", "请输入模型名称", parent=manager_window)
                return

            if model_name in self.models_list:
                messagebox.showinfo("提示", "该模型已存在", parent=manager_window)
                return

            self.models_list.append(model_name)
            self.save_config()
            self.refresh_model_combo()
            refresh_list()
            new_model_entry.delete(0, tk.END)
            messagebox.showinfo("成功", f"模型 '{model_name}' 已添加", parent=manager_window)

        ttk.Button(input_frame, text="添加", command=add_model).pack(side=tk.LEFT, padx=5)
        new_model_entry.bind("<Return>", lambda e: add_model())

        # 模型列表区域
        list_frame = ttk.LabelFrame(manager_window, text="已有模型", padding=10)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # 列表框和滚动条
        listbox_frame = ttk.Frame(list_frame)
        listbox_frame.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(listbox_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        models_listbox = tk.Listbox(
            listbox_frame,
            yscrollcommand=scrollbar.set,
            font=("Arial", 10),
            height=10
        )
        models_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=models_listbox.yview)

        def refresh_list():
            """刷新模型列表显示"""
            models_listbox.delete(0, tk.END)
            for model in self.models_list:
                display_text = f"{model}"
                if model == self.model_name:
                    display_text += " (当前使用)"
                models_listbox.insert(tk.END, display_text)

        refresh_list()

        # 删除按钮
        btn_frame = ttk.Frame(list_frame)
        btn_frame.pack(fill=tk.X, pady=5)

        def delete_model():
            """删除选中的模型"""
            selected_indices = models_listbox.curselection()
            if not selected_indices:
                messagebox.showinfo("提示", "请先选中要删除的模型", parent=manager_window)
                return

            selected_index = selected_indices[0]
            model_to_delete = self.models_list[selected_index]

            # 不允许删除当前使用的模型
            if model_to_delete == self.model_name:
                messagebox.showwarning("警告", "不能删除当前正在使用的模型\n请先切换到其他模型", parent=manager_window)
                return

            # 确认删除
            confirm = messagebox.askyesno(
                "确认删除",
                f"确定要删除模型 '{model_to_delete}' 吗?",
                parent=manager_window
            )

            if confirm:
                self.models_list.remove(model_to_delete)
                self.save_config()
                self.refresh_model_combo()
                refresh_list()
                messagebox.showinfo("成功", f"模型 '{model_to_delete}' 已删除", parent=manager_window)

        ttk.Button(btn_frame, text="删除选中模型", command=delete_model).pack(side=tk.LEFT)

        # 提示信息
        tip_frame = ttk.Frame(manager_window, padding=10)
        tip_frame.pack(fill=tk.X)
        ttk.Label(
            tip_frame,
            text="💡 提示: 添加自定义模型名称后,可在主界面选择使用",
            foreground="gray",
            font=("Arial", 9)
        ).pack()

        # 关闭按钮
        close_btn = ttk.Button(manager_window, text="关闭", command=manager_window.destroy)
        close_btn.pack(pady=10)

    # ========== 工作目录管理方法 ==========
    def _delayed_set_workdir(self):
        """延迟设置工作目录（确保 UI 完全就绪后再执行）"""
        # 强制更新所有待处理的几何管理操作
        self.root.update_idletasks()
        # 等待一帧，确保所有组件渲染完成
        self.root.after(50, self.set_workdir)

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

        # 如果已经有工作目录，先清除旧的临时图片
        if self.current_workdir and self.workdir_temp_images:
            # 从后往前删除临时图片
            for index in sorted(self.workdir_temp_images, reverse=True):
                if index < len(self.reference_images):
                    del self.reference_images[index]

            # 清空临时图片索引
            self.workdir_temp_images = []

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
            messagebox.showinfo(
                "成功",
                f"工作目录已设置:\n{workdir}\n\n从01_Concepts文件夹加载了 {loaded_count} 张图片到临时图库"
            )
        else:
            messagebox.showinfo(
                "成功",
                f"工作目录已设置:\n{workdir}\n\n注意: 未找到01_Concepts文件夹"
            )

    def clear_workdir(self):
        """清除工作目录并移除临时图片"""
        if not self.current_workdir:
            messagebox.showinfo("提示", "当前没有设置工作目录")
            return

        confirm = messagebox.askyesno(
            "确认清除",
            f"确定要清除工作目录吗?\n{self.current_workdir}\n\n这将移除从工作目录加载的临时图片"
        )

        if not confirm:
            return

        # 移除临时加载的图片（从后往前删除）
        for index in sorted(self.workdir_temp_images, reverse=True):
            if index < len(self.reference_images):
                del self.reference_images[index]

        # 更新选中索引（移除已删除的索引）
        self.selected_ref_indices = [
            idx for idx in self.selected_ref_indices
            if idx not in self.workdir_temp_images
        ]

        # 重新调整选中索引（因为删除了一些图片）
        deleted_count = 0
        new_selected_indices = []
        for idx in sorted(self.selected_ref_indices):
            # 计算有多少被删除的索引在当前索引之前
            deleted_before = sum(1 for d_idx in self.workdir_temp_images if d_idx < idx)
            new_selected_indices.append(idx - deleted_before)
        self.selected_ref_indices = new_selected_indices

        # 清空工作目录相关变量
        self.workdir_temp_images = []
        self.current_workdir = None

        # 更新UI
        self.workdir_entry.delete(0, tk.END)
        self.workdir_status_label.config(text="状态: 未设置", foreground="gray")

        # 刷新图像显示
        self.refresh_reference_display()
        messagebox.showinfo("成功", "工作目录已清除")

    def load_workdir_images(self, concepts_folder):
        """加载工作目录01_Concepts文件夹中的图片到临时图库"""
        loaded_count = 0
        image_extensions = ('.png', '.jpg', '.jpeg', '.gif', '.bmp')

        # 清空之前的临时图片索引
        self.workdir_temp_images = []

        try:
            # 遍历文件夹中的所有图片文件
            for filename in os.listdir(concepts_folder):
                if filename.lower().endswith(image_extensions):
                    file_path = os.path.join(concepts_folder, filename)

                    # 检查是否已经在图库中
                    if any(ref["path"] == file_path for ref in self.reference_images):
                        continue

                    try:
                        # 读取图像数据
                        with open(file_path, 'rb') as f:
                            img_data = f.read()

                        # 添加到参考列表
                        current_index = len(self.reference_images)
                        self.reference_images.append({
                            "path": file_path,
                            "data": img_data,
                            "thumbnail": None
                        })

                        # 记录这是临时加载的图片
                        self.workdir_temp_images.append(current_index)
                        loaded_count += 1

                    except Exception as e:
                        print(f"加载图片失败 {file_path}: {e}")

            # 刷新显示（不保存到持久化文件）
            self.refresh_reference_display()

        except Exception as e:
            print(f"加载工作目录图片失败: {e}")

        return loaded_count

    # ========== TAG 管理方法 ==========
    def load_tags(self):
        """加载已保存的标签"""
        if os.path.exists(self.tags_file):
            try:
                with open(self.tags_file, 'r', encoding='utf-8') as f:
                    self.tags_list = json.load(f)
            except:
                self.tags_list = []
        else:
            # 默认标签
            self.tags_list = [
                "cartoon style", "realistic", "3D render", "watercolor",
                "bright colors", "dark mood", "cinematic lighting",
                "detailed", "minimalist", "fantasy", "sci-fi"
            ]
            self.save_tags()

    def save_tags(self):
        """保存标签列表到文件"""
        try:
            with open(self.tags_file, 'w', encoding='utf-8') as f:
                json.dump(self.tags_list, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存标签失败: {e}")

    def load_tag_groups(self):
        """加载已保存的标签组"""
        if os.path.exists(self.tag_groups_file):
            try:
                with open(self.tag_groups_file, 'r', encoding='utf-8') as f:
                    self.tag_groups = json.load(f)
            except:
                self.tag_groups = {}
        else:
            self.tag_groups = {}
            self.save_tag_groups()

    def save_tag_groups(self):
        """保存标签组到文件"""
        try:
            with open(self.tag_groups_file, 'w', encoding='utf-8') as f:
                json.dump(self.tag_groups, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存标签组失败: {e}")

    def refresh_tags_list(self):
        """刷新标签列表显示"""
        self.tags_listbox.delete(0, tk.END)
        for tag in self.tags_list:
            self.tags_listbox.insert(tk.END, tag)

    def add_tag(self):
        """添加新标签"""
        new_tag = self.new_tag_entry.get().strip()
        if not new_tag:
            return

        if new_tag in self.tags_list:
            messagebox.showinfo("提示", "该标签已存在")
            return

        self.tags_list.append(new_tag)
        self.save_tags()
        self.refresh_tags_list()
        self.new_tag_entry.delete(0, tk.END)

    def delete_selected_tags(self):
        """删除选中的标签"""
        selected_indices = self.tags_listbox.curselection()
        if not selected_indices:
            messagebox.showinfo("提示", "请先选中要删除的标签")
            return

        # 从后往前删除（避免索引变化问题）
        for index in reversed(selected_indices):
            del self.tags_list[index]

        self.save_tags()
        self.refresh_tags_list()
        self.selected_tags_label.config(text="无")

    def apply_selected_tags(self):
        """应用选中的标签"""
        selected_indices = self.tags_listbox.curselection()
        self.selected_tags = [self.tags_list[i] for i in selected_indices]

        if self.selected_tags:
            tags_text = ", ".join(self.selected_tags)
            self.selected_tags_label.config(text=tags_text)
        else:
            self.selected_tags_label.config(text="无")

    def refresh_tag_groups_list(self):
        """刷新标签组列表显示"""
        self.tag_groups_listbox.delete(0, tk.END)
        for group_name in sorted(self.tag_groups.keys()):
            tags_count = len(self.tag_groups[group_name])
            display_text = f"{group_name} ({tags_count})"
            self.tag_groups_listbox.insert(tk.END, display_text)

    def save_or_update_tag_group(self):
        """保存或更新标签组"""
        group_name = self.tag_group_entry.get().strip()
        if not group_name:
            messagebox.showwarning("警告", "请输入标签组名称")
            return

        # 获取当前选中的标签
        selected_indices = self.tags_listbox.curselection()
        if not selected_indices:
            messagebox.showwarning("警告", "请先在左侧选择要保存的标签")
            return

        selected_tags = [self.tags_list[i] for i in selected_indices]

        # 检查是否更新现有组
        is_update = group_name in self.tag_groups

        # 保存标签组
        self.tag_groups[group_name] = selected_tags
        self.save_tag_groups()
        self.refresh_tag_groups_list()

        # 清空输入框
        self.tag_group_entry.delete(0, tk.END)

        # 提示信息
        action = "更新" if is_update else "保存"
        messagebox.showinfo("成功", f"标签组 '{group_name}' 已{action}\n包含 {len(selected_tags)} 个标签")

    def apply_tag_group(self):
        """应用选中的标签组"""
        selected_indices = self.tag_groups_listbox.curselection()
        if not selected_indices:
            return

        # 获取选中的标签组名称（去掉数量显示）
        selected_index = selected_indices[0]
        display_text = self.tag_groups_listbox.get(selected_index)
        group_name = display_text.split(" (")[0]

        if group_name not in self.tag_groups:
            return

        # 获取标签组中的标签
        group_tags = self.tag_groups[group_name]

        # 在标签列表中选中这些标签
        self.tags_listbox.selection_clear(0, tk.END)
        for i, tag in enumerate(self.tags_list):
            if tag in group_tags:
                self.tags_listbox.selection_set(i)

        # 应用选中的标签
        self.apply_selected_tags()

    def delete_tag_group(self):
        """删除选中的标签组"""
        selected_indices = self.tag_groups_listbox.curselection()
        if not selected_indices:
            messagebox.showinfo("提示", "请先选中要删除的标签组")
            return

        # 获取选中的标签组名称
        selected_index = selected_indices[0]
        display_text = self.tag_groups_listbox.get(selected_index)
        group_name = display_text.split(" (")[0]

        # 确认删除
        confirm = messagebox.askyesno(
            "确认删除",
            f"确定要删除标签组 '{group_name}' 吗？"
        )

        if confirm:
            del self.tag_groups[group_name]
            self.save_tag_groups()
            self.refresh_tag_groups_list()
            messagebox.showinfo("成功", f"标签组 '{group_name}' 已删除")

    # ========== 任务队列管理方法 ==========
    def start_task_workers(self):
        """启动后台工作线程"""
        for i in range(self.max_concurrent_tasks):
            worker = threading.Thread(target=self._task_worker, daemon=True, name=f"TaskWorker-{i}")
            worker.start()

    def start_result_polling(self):
        """启动结果轮询（定期检查结果队列并更新UI）"""
        self._poll_results()

    def _poll_results(self):
        """轮询结果队列并更新UI"""
        try:
            while not self.result_queue.empty():
                result = self.result_queue.get_nowait()
                task_id = result["task_id"]

                if task_id in self.tasks:
                    if result["status"] == "completed":
                        # 任务完成
                        self.tasks[task_id]["status"] = "completed"
                        self.tasks[task_id]["image_data"] = result["image_data"]
                        self.tasks[task_id]["image_url"] = result.get("image_url", "")
                        self.tasks[task_id]["end_time"] = datetime.now()
                    elif result["status"] == "error":
                        # 任务失败
                        self.tasks[task_id]["status"] = "error"
                        self.tasks[task_id]["error"] = result["error"]
                        self.tasks[task_id]["end_time"] = datetime.now()

                    # 减少活动任务计数
                    with self.task_lock:
                        self.active_tasks = max(0, self.active_tasks - 1)

                    # 刷新任务列表显示
                    self.refresh_task_list()
        except queue.Empty:
            pass
        except Exception as e:
            print(f"轮询结果时出错: {e}")

        # 继续轮询（每500ms检查一次）
        self.root.after(500, self._poll_results)

    def _task_worker(self):
        """后台工作线程 - 处理任务队列"""
        while True:
            try:
                # 从队列获取任务
                task_data = self.task_queue.get()
                if task_data is None:  # None作为退出信号
                    break

                task_id = task_data["task_id"]

                # 更新任务状态为"生成中"
                self.tasks[task_id]["status"] = "generating"
                self.tasks[task_id]["start_time"] = datetime.now()

                # 增加活动任务计数
                with self.task_lock:
                    self.active_tasks += 1

                # 在主线程中刷新UI（线程安全）
                self.root.after(0, self.refresh_task_list)

                try:
                    # 执行图像生成
                    image_data, image_url = self._generate_image_sync(task_data)

                    # 发送成功结果
                    self.result_queue.put({
                        "task_id": task_id,
                        "status": "completed",
                        "image_data": image_data,
                        "image_url": image_url
                    })
                except Exception as e:
                    # 发送失败结果
                    self.result_queue.put({
                        "task_id": task_id,
                        "status": "error",
                        "error": str(e)
                    })

                # 标记任务完成
                self.task_queue.task_done()

            except Exception as e:
                print(f"工作线程出错: {e}")

    def _generate_image_sync(self, task_data):
        """同步生成图像（在后台线程中运行）"""
        prompt = task_data["prompt"]
        size = task_data["size"]
        model_name = task_data["model_name"]
        api_mode = task_data.get("api_mode", "auto")
        selected_ref_images = task_data["ref_images"]

        # 根据 api_mode 判断使用哪种接口
        # auto: 根据模型名自动判断 (gemini -> chat, dall-e -> images)
        # chat: 强制使用 /v1/chat/completions
        # images: 强制使用 /v1/images/generations
        is_gemini = "gemini" in model_name.lower() or "banana" in model_name.lower()

        if api_mode == "auto":
            use_chat_api = is_gemini
        elif api_mode == "chat":
            use_chat_api = True
        else:  # images
            use_chat_api = False

        if use_chat_api and selected_ref_images:
            # ========== Chat API 多模态调用（有参考图片）==========
            content = []
            content.append({"type": "text", "text": prompt})

            for ref_img in selected_ref_images:
                image_b64 = base64.b64encode(ref_img["data"]).decode("utf-8")
                content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{image_b64}"}
                })

            response = self.client.chat.completions.create(
                model=model_name,
                messages=[{"role": "user", "content": content}],
                max_tokens=4096
            )

            response_text = response.choices[0].message.content
            import re

            # 解析响应获取图像
            markdown_match = re.search(r'!\[.*?\]\((https?://[^\)]+)\)', response_text)
            if markdown_match:
                image_url = markdown_match.group(1)
                image_response = requests.get(image_url)
                return image_response.content, image_url
            elif "data:image" in response_text:
                match = re.search(r'data:image/[^;]+;base64,([A-Za-z0-9+/=]+)', response_text)
                if match:
                    image_b64 = match.group(1)
                    image_data = base64.b64decode(image_b64)
                    return image_data, f"gemini_generated_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                else:
                    raise Exception("无法从响应中提取 base64 图像数据")
            elif response_text.strip().startswith("http"):
                image_url = response_text.strip()
                image_response = requests.get(image_url)
                return image_response.content, image_url
            else:
                raise Exception(f"Gemini 转发服务返回格式不支持")

        elif use_chat_api and not selected_ref_images:
            # ========== Chat API 标准调用（无参考图片）==========
            response = self.client.chat.completions.create(
                model=model_name,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=4096
            )

            response_text = response.choices[0].message.content
            import re

            markdown_match = re.search(r'!\[.*?\]\((https?://[^\)]+)\)', response_text)
            if markdown_match:
                image_url = markdown_match.group(1)
                image_response = requests.get(image_url)
                return image_response.content, image_url
            elif "data:image" in response_text:
                match = re.search(r'data:image/[^;]+;base64,([A-Za-z0-9+/=]+)', response_text)
                if match:
                    image_data = base64.b64decode(match.group(1))
                    return image_data, f"gemini_generated_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                else:
                    raise Exception("无法提取 base64 图像数据")
            elif response_text.strip().startswith("http"):
                image_url = response_text.strip()
                image_response = requests.get(image_url)
                return image_response.content, image_url
            else:
                raise Exception(f"响应格式不支持")
        else:
            # ========== Images API 调用 (/v1/images/generations) ==========
            if selected_ref_images:
                prompt_with_refs = f"{prompt}\n\n[基于 {len(selected_ref_images)} 张参考图像生成]"
                response = self.client.images.generate(
                    model=model_name,
                    prompt=prompt_with_refs,
                    size=size,
                    quality="standard",
                    n=1,
                )
            else:
                response = self.client.images.generate(
                    model=model_name,
                    prompt=prompt,
                    size=size,
                    quality="standard",
                    n=1,
                )

            image_url = response.data[0].url
            image_response = requests.get(image_url)
            return image_response.content, image_url

    def submit_generation_task(self, description, tags, size):
        """提交图像生成任务到队列"""
        if not self.client:
            messagebox.showwarning("警告", "请先设置 API Key")
            return

        # 组合提示词
        prompt = description
        if tags:
            tags_str = ", ".join(tags)
            prompt = f"{description}, {tags_str}"

        # 获取选中的参考图像
        selected_ref_images = [self.reference_images[i] for i in self.selected_ref_indices]

        # 创建任务ID
        task_id = str(uuid.uuid4())

        # 创建任务数据
        task_data = {
            "task_id": task_id,
            "prompt": prompt,
            "description": description,
            "tags": tags,
            "size": size,
            "model_name": self.model_name,
            "api_mode": self.api_mode,
            "ref_images": selected_ref_images,
            "status": "queued",  # 状态: queued, generating, completed, error
            "create_time": datetime.now(),
            "start_time": None,
            "end_time": None,
            "image_data": None,
            "image_url": None,
            "error": None
        }

        # 保存任务
        self.tasks[task_id] = task_data

        # 添加到队列
        self.task_queue.put(task_data)

        # 刷新任务列表
        self.refresh_task_list()

        return task_id

    def refresh_task_list(self):
        """刷新任务列表显示"""
        # 清空现有显示
        for widget in self.task_cards_frame.winfo_children():
            widget.destroy()

        # 统计任务状态
        queued_count = sum(1 for t in self.tasks.values() if t["status"] == "queued")
        generating_count = sum(1 for t in self.tasks.values() if t["status"] == "generating")
        completed_count = sum(1 for t in self.tasks.values() if t["status"] == "completed")
        error_count = sum(1 for t in self.tasks.values() if t["status"] == "error")

        # 更新统计标签
        self.task_stats_label.config(
            text=f"活动任务: {generating_count} | 排队中: {queued_count} | 已完成: {completed_count} | 失败: {error_count}"
        )

        # 按时间排序（最新的在前）
        sorted_tasks = sorted(self.tasks.items(), key=lambda x: x[1]["create_time"], reverse=True)

        # 创建任务卡片（水平排列）
        for col, (task_id, task) in enumerate(sorted_tasks):
            self._create_task_card(task, col)

        # 更新滚动区域
        self.task_cards_frame.update_idletasks()
        self.task_canvas.configure(scrollregion=self.task_canvas.bbox("all"))

    def _create_task_card(self, task, col):
        """创建单个任务卡片"""
        task_id = task["task_id"]
        status = task["status"]

        # 卡片容器
        card = ttk.Frame(self.task_cards_frame, relief=tk.RAISED, borderwidth=2, width=200)
        card.grid(row=0, column=col, padx=5, pady=5, sticky=tk.NS)

        # 状态颜色
        status_colors = {
            "queued": "gray",
            "generating": "blue",
            "completed": "green",
            "error": "red"
        }
        status_texts = {
            "queued": "⏳ 排队中",
            "generating": "🎨 生成中",
            "completed": "✅ 已完成",
            "error": "❌ 失败"
        }

        # 状态标签
        status_label = ttk.Label(
            card,
            text=status_texts.get(status, status),
            foreground=status_colors.get(status, "black"),
            font=("Arial", 9, "bold")
        )
        status_label.pack(pady=5)

        # 预览图（如果已完成）
        if status == "completed" and task["image_data"]:
            try:
                img = Image.open(io.BytesIO(task["image_data"]))
                img.thumbnail((150, 150), Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(img)

                # 保持引用
                if not hasattr(self, 'task_photos'):
                    self.task_photos = []
                self.task_photos.append(photo)

                # 图像标签（可点击）
                img_label = tk.Label(card, image=photo, cursor="hand2")
                img_label.pack(pady=5)
                img_label.bind("<Button-1>", lambda e, tid=task_id: self.load_task_to_preview(tid))

            except Exception as e:
                ttk.Label(card, text=f"预览失败", foreground="red").pack()
        elif status == "generating":
            ttk.Label(card, text="生成中...", foreground="blue").pack(pady=20)
        elif status == "queued":
            ttk.Label(card, text="等待中...", foreground="gray").pack(pady=20)
        elif status == "error":
            error_msg = task.get("error", "未知错误")
            # 创建可滚动的错误信息显示
            error_frame = ttk.Frame(card)
            error_frame.pack(pady=5, fill=tk.BOTH, expand=True)

            error_text = tk.Text(error_frame, wrap=tk.WORD, width=22, height=4,
                                font=("Arial", 8), fg="red", bg="#fff0f0")
            error_text.insert("1.0", error_msg)
            error_text.config(state=tk.DISABLED)
            error_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

            # 添加滚动条
            error_scroll = ttk.Scrollbar(error_frame, orient=tk.VERTICAL, command=error_text.yview)
            error_scroll.pack(side=tk.RIGHT, fill=tk.Y)
            error_text.config(yscrollcommand=error_scroll.set)

        # 提示词摘要
        prompt_summary = task["description"][:40] + "..." if len(task["description"]) > 40 else task["description"]
        ttk.Label(card, text=prompt_summary, wraplength=180, font=("Arial", 8)).pack(pady=5)

        # 时间信息
        if task["end_time"]:
            elapsed = (task["end_time"] - task["start_time"]).total_seconds()
            time_text = f"用时: {elapsed:.1f}s"
        elif task["start_time"]:
            elapsed = (datetime.now() - task["start_time"]).total_seconds()
            time_text = f"已用: {elapsed:.1f}s"
        else:
            time_text = "待处理"

        ttk.Label(card, text=time_text, font=("Arial", 7), foreground="gray").pack()

    def load_task_to_preview(self, task_id):
        """加载任务结果到预览区"""
        if task_id not in self.tasks:
            return

        task = self.tasks[task_id]
        if task["status"] != "completed" or not task["image_data"]:
            messagebox.showinfo("提示", "该任务尚未完成或无图像数据")
            return

        # 加载到预览区
        self.generated_image_data = task["image_data"]
        self.generated_image_url = task["image_url"]
        self.display_image(task["image_data"])

        # 启用保存按钮
        self.save_btn.config(state=tk.NORMAL)
        self.open_folder_btn.config(state=tk.NORMAL)


    def clear_completed_tasks(self):
        """清空已完成的任务"""
        if not self.tasks:
            messagebox.showinfo("提示", "任务列表为空")
            return

        # 筛选出已完成和失败的任务
        to_remove = [tid for tid, task in self.tasks.items() if task["status"] in ["completed", "error"]]

        if not to_remove:
            messagebox.showinfo("提示", "没有已完成或失败的任务")
            return

        confirm = messagebox.askyesno("确认", f"确定要清空 {len(to_remove)} 个已完成/失败的任务吗？")
        if confirm:
            for tid in to_remove:
                del self.tasks[tid]

            self.refresh_task_list()
            messagebox.showinfo("成功", f"已清空 {len(to_remove)} 个任务")

    # ========== 图像生成 ==========
    def show_prompt_preview(self, description, tags, prompt, ref_images_count):
        """显示提示词预览弹窗"""
        preview_window = tk.Toplevel(self.root)
        preview_window.title("生成预览 - 确认发送")
        preview_window.geometry("600x550")
        preview_window.transient(self.root)
        preview_window.grab_set()

        # 标题
        title_frame = ttk.Frame(preview_window, padding=10)
        title_frame.pack(fill=tk.X)
        ttk.Label(title_frame, text="即将发送的内容", font=("Arial", 12, "bold")).pack()

        # 内容区域
        content_frame = ttk.Frame(preview_window, padding=10)
        content_frame.pack(fill=tk.BOTH, expand=True)

        # 原始描述
        ttk.Label(content_frame, text="原始描述:", font=("Arial", 10, "bold")).pack(anchor=tk.W, pady=(0, 5))
        desc_text = tk.Text(content_frame, height=3, wrap=tk.WORD, font=("Arial", 9), bg="#f0f0f0")
        desc_text.pack(fill=tk.X, pady=(0, 10))
        desc_text.insert("1.0", description)
        desc_text.config(state=tk.DISABLED)

        # 选中的标签
        ttk.Label(content_frame, text="已选标签:", font=("Arial", 10, "bold")).pack(anchor=tk.W, pady=(0, 5))
        tags_text = tk.Text(content_frame, height=2, wrap=tk.WORD, font=("Arial", 9), bg="#f0f0f0")
        tags_text.pack(fill=tk.X, pady=(0, 10))
        if tags:
            tags_text.insert("1.0", ", ".join(tags))
        else:
            tags_text.insert("1.0", "无")
        tags_text.config(state=tk.DISABLED)

        # 参考图像
        ttk.Label(content_frame, text="参考图像:", font=("Arial", 10, "bold")).pack(anchor=tk.W, pady=(0, 5))
        ref_text = tk.Text(content_frame, height=2, wrap=tk.WORD, font=("Arial", 9), bg="#f0f0f0")
        ref_text.pack(fill=tk.X, pady=(0, 10))
        if ref_images_count > 0:
            ref_text.insert("1.0", f"已选中 {ref_images_count} 张参考图像，将一起发送给AI")
        else:
            ref_text.insert("1.0", "无")
        ref_text.config(state=tk.DISABLED)

        # 最终完整提示词
        ttk.Label(content_frame, text="完整提示词 (将发送至API):", font=("Arial", 10, "bold"), foreground="blue").pack(anchor=tk.W, pady=(0, 5))
        prompt_text = scrolledtext.ScrolledText(content_frame, height=5, wrap=tk.WORD, font=("Arial", 9, "bold"), bg="#e8f4f8")
        prompt_text.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        prompt_text.insert("1.0", prompt)
        prompt_text.config(state=tk.DISABLED)

        # 生成参数
        params_frame = ttk.Frame(content_frame)
        params_frame.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(params_frame, text=f"模型: {self.model_name}  |  尺寸: {self.size_var.get()}", font=("Arial", 9), foreground="gray").pack(anchor=tk.W)

        # 按钮区域
        btn_frame = ttk.Frame(preview_window, padding=10)
        btn_frame.pack(fill=tk.X)

        # 用于存储用户选择
        self.preview_confirmed = False

        def confirm():
            self.preview_confirmed = True
            preview_window.destroy()

        def cancel():
            self.preview_confirmed = False
            preview_window.destroy()

        ttk.Button(btn_frame, text="✓ 确认发送", command=confirm, style="Accent.TButton").pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)
        ttk.Button(btn_frame, text="✗ 取消", command=cancel).pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)

        # 居中显示
        preview_window.update_idletasks()
        x = (preview_window.winfo_screenwidth() // 2) - (preview_window.winfo_width() // 2)
        y = (preview_window.winfo_screenheight() // 2) - (preview_window.winfo_height() // 2)
        preview_window.geometry(f"+{x}+{y}")

        # 等待窗口关闭
        self.root.wait_window(preview_window)

        return self.preview_confirmed

    def show_progress_dialog(self):
        """显示生成进度弹窗"""
        progress_window = tk.Toplevel(self.root)
        progress_window.title("正在生成图像...")
        progress_window.geometry("400x180")
        progress_window.transient(self.root)
        progress_window.grab_set()

        # 禁用关闭按钮
        progress_window.protocol("WM_DELETE_WINDOW", lambda: None)

        # 内容
        frame = ttk.Frame(progress_window, padding=20)
        frame.pack(fill=tk.BOTH, expand=True)

        # 图标和文字
        ttk.Label(frame, text="🎨", font=("Arial", 32)).pack(pady=(10, 5))
        ttk.Label(frame, text="正在生成图像...", font=("Arial", 12, "bold")).pack(pady=5)
        ttk.Label(frame, text="请耐心等待,这可能需要几秒钟", font=("Arial", 9), foreground="gray").pack(pady=5)

        # 进度条
        progress_bar = ttk.Progressbar(frame, mode='indeterminate', length=300)
        progress_bar.pack(pady=15)
        progress_bar.start(10)

        # 居中显示
        progress_window.update_idletasks()
        x = (progress_window.winfo_screenwidth() // 2) - (progress_window.winfo_width() // 2)
        y = (progress_window.winfo_screenheight() // 2) - (progress_window.winfo_height() // 2)
        progress_window.geometry(f"+{x}+{y}")

        return progress_window

    def generate_image(self):
        """生成图像（改为提交任务到队列）"""
        if not self.client:
            messagebox.showwarning("警告", "请先设置 API Key")
            return

        # 获取描述文本
        description = self.description_text.get("1.0", tk.END).strip()
        if not description or description.startswith("在这里输入"):
            messagebox.showwarning("警告", "请输入图像描述")
            return

        # 组合描述和标签
        prompt = description
        if self.selected_tags:
            tags_str = ", ".join(self.selected_tags)
            prompt = f"{description}, {tags_str}"

        # 获取选中的参考图像
        selected_ref_images = [self.reference_images[i] for i in self.selected_ref_indices]

        # 显示预览弹窗,等待用户确认
        if not self.show_prompt_preview(description, self.selected_tags, prompt, len(selected_ref_images)):
            return  # 用户取消了

        # 提交任务到队列（不再阻塞等待）
        task_id = self.submit_generation_task(description, self.selected_tags, self.size_var.get())

    # 以下是旧的同步生成代码（已废弃，保留用于_generate_image_sync）
    def _old_generate_image_code(self):
        """旧的同步生成代码（仅用于参考，实际不调用）"""
        try:
            # 检测是否为 Gemini API (通过 model_name 判断)
            is_gemini = "gemini" in self.model_name.lower()

            if is_gemini and selected_ref_images:
                # ========== Gemini API 多模态调用（有参考图片）==========
                # 使用 OpenAI 兼容格式 + base64 编码图片
                import base64

                # 构建 messages（OpenAI 兼容格式）
                content = []

                # 添加文字描述
                content.append({"type": "text", "text": prompt})

                # 添加参考图像（base64 编码）
                for ref_img in selected_ref_images:
                    image_b64 = base64.b64encode(ref_img["data"]).decode("utf-8")
                    content.append({
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{image_b64}"
                        }
                    })

                # 调用 OpenAI 兼容接口（转发服务通常支持这种格式）
                response = self.client.chat.completions.create(
                    model=self.model_name,
                    messages=[
                        {
                            "role": "user",
                            "content": content
                        }
                    ],
                    max_tokens=4096
                )

                # 从响应中提取图像数据（支持多种格式）
                response_text = response.choices[0].message.content
                import re

                # 1. 尝试提取 Markdown 格式的图片链接 ![image](url)
                markdown_match = re.search(r'!\[.*?\]\((https?://[^\)]+)\)', response_text)
                if markdown_match:
                    image_url = markdown_match.group(1)
                    image_response = requests.get(image_url)
                    self.generated_image_data = image_response.content
                    self.generated_image_url = image_url
                # 2. 尝试提取 base64 数据
                elif "data:image" in response_text:
                    match = re.search(r'data:image/[^;]+;base64,([A-Za-z0-9+/=]+)', response_text)
                    if match:
                        image_b64 = match.group(1)
                        self.generated_image_data = base64.b64decode(image_b64)
                        self.generated_image_url = f"gemini_generated_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                    else:
                        raise Exception("无法从响应中提取 base64 图像数据")
                # 3. 尝试纯 URL
                elif response_text.strip().startswith("http"):
                    image_url = response_text.strip()
                    image_response = requests.get(image_url)
                    self.generated_image_data = image_response.content
                    self.generated_image_url = image_url
                else:
                    raise Exception(f"Gemini 转发服务返回格式不支持。响应内容:\n{response_text[:300]}")

            elif is_gemini and not selected_ref_images:
                # ========== Gemini API 标准调用（无参考图片）==========
                response = self.client.chat.completions.create(
                    model=self.model_name,
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=4096
                )

                response_text = response.choices[0].message.content

                # 解析返回的图像（支持多种格式）
                import base64, re

                # 1. 尝试提取 Markdown 格式的图片链接 ![image](url)
                markdown_match = re.search(r'!\[.*?\]\((https?://[^\)]+)\)', response_text)
                if markdown_match:
                    image_url = markdown_match.group(1)
                    image_response = requests.get(image_url)
                    self.generated_image_data = image_response.content
                    self.generated_image_url = image_url
                # 2. 尝试提取 base64 数据
                elif "data:image" in response_text:
                    match = re.search(r'data:image/[^;]+;base64,([A-Za-z0-9+/=]+)', response_text)
                    if match:
                        self.generated_image_data = base64.b64decode(match.group(1))
                        self.generated_image_url = f"gemini_generated_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                    else:
                        raise Exception("无法提取 base64 图像数据")
                # 3. 尝试纯 URL
                elif response_text.strip().startswith("http"):
                    image_url = response_text.strip()
                    image_response = requests.get(image_url)
                    self.generated_image_data = image_response.content
                    self.generated_image_url = image_url
                else:
                    raise Exception(f"响应格式不支持，无法提取图像。响应内容:\n{response_text[:300]}")

            else:
                # ========== OpenAI/DALL-E API 调用 ==========
                if selected_ref_images:
                    # 将参考图像信息添加到prompt中（注意：DALL-E不支持真正的图片参考）
                    prompt_with_refs = f"{prompt}\n\n[基于 {len(selected_ref_images)} 张参考图像生成]"
                    response = self.client.images.generate(
                        model=self.model_name,
                        prompt=prompt_with_refs,
                        size=self.size_var.get(),
                        quality="standard",
                        n=1,
                    )
                else:
                    # 标准调用（无参考图像）
                    response = self.client.images.generate(
                        model=self.model_name,
                        prompt=prompt,
                        size=self.size_var.get(),
                        quality="standard",
                        n=1,
                    )

                # 获取图像 URL
                self.generated_image_url = response.data[0].url

                # 下载图像
                image_response = requests.get(self.generated_image_url)
                self.generated_image_data = image_response.content

            # 关闭进度窗口
            progress_window.destroy()

            # 显示图像
            self.display_image(self.generated_image_data)

            # 启用保存按钮
            self.save_btn.config(state=tk.NORMAL)
            self.open_folder_btn.config(state=tk.NORMAL)

            ref_info = f"\n使用了 {len(selected_ref_images)} 张参考图像" if selected_ref_images else ""
            messagebox.showinfo("成功", f"图像生成成功!{ref_info}")

        except Exception as e:
            # 关闭进度窗口
            progress_window.destroy()
            messagebox.showerror("错误", f"图像生成失败:\n{str(e)}")

        finally:
            # 恢复按钮
            self.generate_btn.config(state=tk.NORMAL, text="🎨 生成图像")

    def display_image(self, image_data):
        """在预览区域显示图像"""
        # 删除占位文字
        self.preview_canvas.delete("placeholder")

        # 加载图像
        image = Image.open(io.BytesIO(image_data))

        # 获取画布尺寸
        canvas_width = self.preview_canvas.winfo_width()
        canvas_height = self.preview_canvas.winfo_height()

        # 画布尚未渲染时使用默认尺寸
        if canvas_width <= 1:
            canvas_width = 600
        if canvas_height <= 1:
            canvas_height = 600

        # 计算缩放比例
        img_width, img_height = image.size
        scale = min(canvas_width / img_width, canvas_height / img_height) * 0.95

        new_width = int(img_width * scale)
        new_height = int(img_height * scale)

        # 缩放图像
        image_resized = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

        # 转换为 PhotoImage
        self.preview_photo = ImageTk.PhotoImage(image_resized)

        # 在画布中心显示图像
        self.preview_canvas.delete("all")
        self.preview_canvas.create_image(
            canvas_width // 2,
            canvas_height // 2,
            image=self.preview_photo,
            anchor=tk.CENTER
        )

    # ========== 保存相关 ==========
    def choose_save_directory(self):
        """选择保存目录（为未来与其他工具联动预留）"""
        directory = filedialog.askdirectory(title="选择保存目录")
        if directory:
            self.current_save_dir = directory
            self.save_path_label.config(text=f"保存路径: {directory}", foreground="green")

    def save_image(self):
        """保存图像到01_Concepts文件夹"""
        if not self.generated_image_data:
            messagebox.showwarning("警告", "没有可保存的图像")
            return

        # 如果设置了工作目录，保存到01_Concepts文件夹
        if self.current_workdir:
            save_dir = os.path.join(self.current_workdir, "01_Concepts")

            # 确保目录存在
            if not os.path.exists(save_dir):
                try:
                    os.makedirs(save_dir)
                except Exception as e:
                    messagebox.showerror("错误", f"创建目录失败:\n{str(e)}")
                    return

            # 从工作目录路径中提取项目名称
            project_name = os.path.basename(self.current_workdir)

            # 生成文件名（使用项目名称 + 时间戳）
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{project_name}_{timestamp}.png"
            filepath = os.path.join(save_dir, filename)

            try:
                # 保存图像
                with open(filepath, 'wb') as f:
                    f.write(self.generated_image_data)

                # 保存元数据（描述信息）
                self.save_metadata(save_dir, filename)

                # 添加到图库中
                self.reference_images.append({
                    "path": filepath,
                    "data": self.generated_image_data,
                    "thumbnail": None
                })

                # 记录为临时图片（属于工作目录）
                self.workdir_temp_images.append(len(self.reference_images) - 1)

                # 刷新图库显示
                self.refresh_reference_display()

                messagebox.showinfo("成功", f"图像已保存:\n{filepath}\n\n并已添加到图库中")

            except Exception as e:
                messagebox.showerror("错误", f"保存失败:\n{str(e)}")

        else:
            # 没有工作目录时，使用原有逻辑
            # 使用预设目录或弹出对话框
            if self.current_save_dir:
                save_dir = self.current_save_dir
            else:
                save_dir = filedialog.askdirectory(title="选择保存目录")
                if not save_dir:
                    return

            # 生成文件名（时间戳）
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"ai_generated_{timestamp}.png"
            filepath = os.path.join(save_dir, filename)

            try:
                # 保存图像
                with open(filepath, 'wb') as f:
                    f.write(self.generated_image_data)

                messagebox.showinfo("成功", f"图像已保存到:\n{filepath}")

                # 保存元数据（描述信息）
                self.save_metadata(save_dir, filename)

            except Exception as e:
                messagebox.showerror("错误", f"保存失败:\n{str(e)}")

    def save_metadata(self, save_dir, image_filename):
        """保存图像元数据"""
        metadata = {
            "filename": image_filename,
            "timestamp": datetime.now().isoformat(),
            "description": self.description_text.get("1.0", tk.END).strip(),
            "tags": self.selected_tags,
            "size": self.size_var.get(),
            "url": self.generated_image_url
        }

        metadata_file = os.path.join(save_dir, f"{os.path.splitext(image_filename)[0]}_metadata.json")
        try:
            with open(metadata_file, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存元数据失败: {e}")

    # ========== 图像参考管理方法 ==========
    def load_reference_images(self):
        """加载参考图像列表"""
        if os.path.exists(self.image_refs_file):
            try:
                with open(self.image_refs_file, 'r', encoding='utf-8') as f:
                    refs_data = json.load(f)
                    # 加载图像数据
                    for ref in refs_data:
                        if os.path.exists(ref["path"]):
                            try:
                                with open(ref["path"], 'rb') as img_file:
                                    img_data = img_file.read()
                                    self.reference_images.append({
                                        "path": ref["path"],
                                        "data": img_data,
                                        "thumbnail": None  # 延迟创建缩略图
                                    })
                            except Exception as e:
                                print(f"加载图像失败 {ref['path']}: {e}")
            except Exception as e:
                print(f"加载参考图像列表失败: {e}")

    def save_reference_images(self):
        """保存参考图像列表"""
        try:
            refs_data = [{"path": ref["path"]} for ref in self.reference_images]
            with open(self.image_refs_file, 'w', encoding='utf-8') as f:
                json.dump(refs_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存参考图像列表失败: {e}")

    def load_image_groups(self):
        """加载图像组"""
        if os.path.exists(self.image_groups_file):
            try:
                with open(self.image_groups_file, 'r', encoding='utf-8') as f:
                    self.image_groups = json.load(f)
            except Exception as e:
                print(f"加载图像组失败: {e}")
                self.image_groups = {}

    def save_image_groups_data(self):
        """保存图像组到文件"""
        try:
            with open(self.image_groups_file, 'w', encoding='utf-8') as f:
                json.dump(self.image_groups, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存图像组失败: {e}")

    def import_reference_images(self):
        """导入参考图像"""
        file_paths = filedialog.askopenfilenames(
            title="选择参考图像",
            filetypes=[
                ("图像文件", "*.png *.jpg *.jpeg *.gif *.bmp"),
                ("所有文件", "*.*")
            ]
        )

        if not file_paths:
            return

        for path in file_paths:
            try:
                # 读取图像数据
                with open(path, 'rb') as f:
                    img_data = f.read()

                # 获取文件扩展名
                _, ext = os.path.splitext(path)
                if not ext:
                    ext = '.png'

                # 按时间命名: Ref_YYYYMMDD_HHMMSS_nnn.ext
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

                # 检查是否有同名文件，添加序号避免冲突
                counter = 0
                while True:
                    new_filename = f"Ref_{timestamp}_{counter:03d}{ext}"
                    new_path = os.path.join(self.references_folder, new_filename)
                    if not os.path.exists(new_path):
                        break
                    counter += 1

                # 保存到references文件夹
                with open(new_path, 'wb') as f:
                    f.write(img_data)

                # 添加到参考列表
                self.reference_images.append({
                    "path": new_path,
                    "data": img_data,
                    "thumbnail": None,
                    "source": "persistent"  # 标记来源为持久文件夹
                })
            except Exception as e:
                messagebox.showerror("错误", f"导入图像失败 {path}:\n{str(e)}")

        # 保存并刷新显示
        self.save_reference_images()
        self.refresh_reference_display()

    def add_generated_to_references(self):
        """将生成的图像添加到参考列表"""
        if not self.generated_image_data:
            messagebox.showwarning("警告", "没有可添加的生成图像")
            return

        # 按时间命名保存到references文件夹
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 检查是否有同名文件，添加序号避免冲突
        counter = 0
        while True:
            new_filename = f"Gen_{timestamp}_{counter:03d}.png"
            new_path = os.path.join(self.references_folder, new_filename)
            if not os.path.exists(new_path):
                break
            counter += 1

        try:
            # 保存到references文件夹
            with open(new_path, 'wb') as f:
                f.write(self.generated_image_data)

            # 添加到参考列表
            self.reference_images.append({
                "path": new_path,
                "data": self.generated_image_data,
                "thumbnail": None,
                "source": "persistent"  # 标记来源为持久文件夹
            })

            # 保存并刷新显示
            self.save_reference_images()
            self.refresh_reference_display()
        except Exception as e:
            messagebox.showerror("错误", f"添加图像失败:\n{str(e)}")

    def delete_selected_references(self):
        """删除选中的参考图像"""
        if not self.selected_ref_indices:
            messagebox.showinfo("提示", "请先选中要删除的图像")
            return

        # 确认删除
        confirm = messagebox.askyesno(
            "确认删除",
            f"确定要删除选中的 {len(self.selected_ref_indices)} 张图像吗？"
        )

        if not confirm:
            return

        # 从后往前删除
        for index in sorted(self.selected_ref_indices, reverse=True):
            del self.reference_images[index]

        self.selected_ref_indices = []
        self.save_reference_images()
        self.refresh_reference_display()

    def clear_references(self):
        """清空所有参考图像"""
        if not self.reference_images:
            messagebox.showinfo("提示", "参考列表已经是空的")
            return

        confirm = messagebox.askyesno(
            "确认清空",
            "确定要清空所有参考图像吗？"
        )

        if confirm:
            self.reference_images = []
            self.selected_ref_indices = []
            self.save_reference_images()
            self.refresh_reference_display()

    def open_references_folder(self):
        """打开参考图像文件夹 - 优先打开工作目录的Concepts文件夹"""
        import subprocess
        try:
            # 优先打开工作目录的 01_Concepts 文件夹
            if self.current_workdir:
                concepts_folder = os.path.join(self.current_workdir, "01_Concepts")
                if os.path.exists(concepts_folder):
                    target_folder = concepts_folder
                else:
                    target_folder = self.references_folder
            else:
                target_folder = self.references_folder

            if os.name == 'nt':  # Windows
                os.startfile(target_folder)
            elif os.name == 'posix':  # macOS/Linux
                subprocess.Popen(['xdg-open', target_folder])
        except Exception as e:
            messagebox.showerror("错误", f"无法打开文件夹:\n{str(e)}")

    def refresh_references_from_folder(self):
        """刷新参考图像列表 - 从工作目录Concepts文件夹和持久references文件夹加载"""
        try:
            # 清空当前列表
            self.reference_images = []
            self.selected_ref_indices = []

            # 支持的图像格式
            image_extensions = ['.png', '.jpg', '.jpeg', '.gif', '.bmp']

            # 1. 优先加载工作目录的 01_Concepts 文件夹
            if self.current_workdir:
                concepts_folder = os.path.join(self.current_workdir, "01_Concepts")
                if os.path.exists(concepts_folder):
                    for filename in sorted(os.listdir(concepts_folder)):
                        file_path = os.path.join(concepts_folder, filename)

                        # 检查是否为图像文件
                        _, ext = os.path.splitext(filename)
                        if ext.lower() not in image_extensions:
                            continue

                        try:
                            # 读取图像数据
                            with open(file_path, 'rb') as f:
                                img_data = f.read()

                            # 添加到参考列表
                            self.reference_images.append({
                                "path": file_path,
                                "data": img_data,
                                "thumbnail": None,
                                "source": "workdir"  # 标记来源
                            })
                        except Exception as e:
                            print(f"读取工作目录图像失败 {filename}: {e}")

            # 2. 加载持久references文件夹
            if not os.path.exists(self.references_folder):
                os.makedirs(self.references_folder, exist_ok=True)

            for filename in sorted(os.listdir(self.references_folder)):
                file_path = os.path.join(self.references_folder, filename)

                # 检查是否为图像文件
                _, ext = os.path.splitext(filename)
                if ext.lower() not in image_extensions:
                    continue

                try:
                    # 读取图像数据
                    with open(file_path, 'rb') as f:
                        img_data = f.read()

                    # 添加到参考列表
                    self.reference_images.append({
                        "path": file_path,
                        "data": img_data,
                        "thumbnail": None,
                        "source": "persistent"  # 标记来源
                    })
                except Exception as e:
                    print(f"读取持久参考图像失败 {filename}: {e}")

            # 保存并刷新显示
            self.save_reference_images()
            self.refresh_reference_display()

        except Exception as e:
            messagebox.showerror("错误", f"刷新失败:\n{str(e)}")

    def refresh_reference_display(self):
        """刷新参考图像显示"""
        # 确保 Frame 已经完成布局
        self.ref_images_frame.update_idletasks()

        # 清空现有显示
        for widget in self.ref_images_frame.winfo_children():
            widget.destroy()

        # 清空旧的 PhotoImage 引用
        self.photo_references.clear()

        if not self.reference_images:
            # 显示提示
            ttk.Label(
                self.ref_images_frame,
                text="暂无参考图像\n点击上方按钮导入",
                foreground="gray",
                font=("Arial", 10)
            ).pack(pady=50)
            self.ref_selected_label.config(text="✓ 已选中: 0 张")
            return

        # 创建图像卡片（网格布局，每行2列）
        cols = 2
        for idx, ref in enumerate(self.reference_images):
            row = idx // cols
            col = idx % cols

            # 创建图像卡片Frame
            card_frame = ttk.Frame(self.ref_images_frame, relief=tk.RAISED, borderwidth=2)
            card_frame.grid(row=row, column=col, padx=5, pady=5, sticky=tk.NSEW)

            # 创建缩略图
            try:
                img = Image.open(io.BytesIO(ref["data"]))
                img.thumbnail((150, 150), Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(img)

                # 保持 PhotoImage 对象的强引用（防止垃圾回收）
                self.photo_references.append(photo)
                ref["thumbnail"] = photo  # 也在 ref 中保存引用

                # 图像标签（作为按钮）
                img_label = tk.Label(card_frame, image=photo, cursor="hand2")
                img_label.pack(padx=5, pady=5)

                # 绑定点击事件
                img_label.bind("<Button-1>", lambda e, i=idx: self.toggle_reference_selection(i))

                # 绑定右键菜单
                img_label.bind("<Button-3>", lambda e, i=idx: self.show_reference_context_menu(e, i))

                # 选中状态指示
                status_text = "✓ 已选中" if idx in self.selected_ref_indices else "点击选择"
                status_label = ttk.Label(
                    card_frame,
                    text=status_text,
                    foreground="green" if idx in self.selected_ref_indices else "gray",
                    font=("Arial", 8, "bold")
                )
                status_label.pack(pady=2)

                # 来源标识
                source = ref.get("source", "unknown")
                source_text = "📁 工作目录" if source == "workdir" else "💾 持久参考"
                source_color = "blue" if source == "workdir" else "purple"
                source_label = ttk.Label(
                    card_frame,
                    text=source_text,
                    foreground=source_color,
                    font=("Arial", 7)
                )
                source_label.pack(pady=0)

                # 保存标签引用以便更新
                card_frame.status_label = status_label

                # 如果选中，高亮边框
                if idx in self.selected_ref_indices:
                    card_frame.config(relief=tk.SOLID, borderwidth=3)
                    card_frame.config(style="Selected.TFrame")

            except Exception as e:
                ttk.Label(card_frame, text=f"加载失败\n{str(e)[:20]}", foreground="red").pack()
                print(f"加载图片失败 {ref.get('path', 'unknown')}: {e}")

        # 更新选中计数
        self.ref_selected_label.config(text=f"✓ 已选中: {len(self.selected_ref_indices)} 张")

        # 配置网格权重
        for i in range(cols):
            self.ref_images_frame.columnconfigure(i, weight=1)

        # 强制更新 Canvas 滚动区域
        self.ref_images_frame.update_idletasks()
        self.ref_canvas.configure(scrollregion=self.ref_canvas.bbox("all"))

    def toggle_reference_selection(self, index):
        """切换参考图像选中状态"""
        if index in self.selected_ref_indices:
            self.selected_ref_indices.remove(index)
        else:
            self.selected_ref_indices.append(index)

        # 刷新显示
        self.refresh_reference_display()

    def show_reference_context_menu(self, event, index):
        """显示参考图右键菜单"""
        # 创建右键菜单
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="在Photoshop中打开", command=lambda: self.open_in_photoshop(index))
        menu.add_command(label="在文件管理器中显示", command=lambda: self.show_in_explorer(index))

        # 显示菜单
        menu.post(event.x_root, event.y_root)

    def open_in_photoshop(self, index):
        """在Photoshop中打开参考图"""
        if not self.photoshop_path or not os.path.exists(self.photoshop_path):
            messagebox.showwarning("警告", "请先设置Photoshop路径")
            return

        try:
            import subprocess
            ref_image = self.reference_images[index]
            image_path = ref_image["path"]

            # 使用subprocess打开PS并加载图片
            subprocess.Popen([self.photoshop_path, image_path])
        except Exception as e:
            messagebox.showerror("错误", f"无法在Photoshop中打开图像:\n{str(e)}")

    def show_in_explorer(self, index):
        """在文件管理器中显示参考图"""
        try:
            import subprocess
            ref_image = self.reference_images[index]
            image_path = ref_image["path"]

            if os.name == 'nt':  # Windows
                subprocess.Popen(['explorer', '/select,', os.path.normpath(image_path)])
            elif os.name == 'posix':  # macOS/Linux
                subprocess.Popen(['xdg-open', os.path.dirname(image_path)])
        except Exception as e:
            messagebox.showerror("错误", f"无法打开文件位置:\n{str(e)}")

    def save_image_group(self):
        """保存当前选中的图像为组"""
        group_name = self.image_group_entry.get().strip()
        if not group_name:
            messagebox.showwarning("警告", "请输入图像组名称")
            return

        if not self.selected_ref_indices:
            messagebox.showwarning("警告", "请先选中要保存的图像")
            return

        # 保存图像路径
        selected_refs = [self.reference_images[i]["path"] for i in self.selected_ref_indices]
        self.image_groups[group_name] = selected_refs

        self.save_image_groups_data()
        self.refresh_image_groups_list()
        self.image_group_entry.delete(0, tk.END)

        messagebox.showinfo("成功", f"图像组 '{group_name}' 已保存\n包含 {len(selected_refs)} 张图像")

    def load_image_group(self):
        """加载选中的图像组"""
        selected_indices = self.image_groups_listbox.curselection()
        if not selected_indices:
            return

        # 获取组名
        selected_index = selected_indices[0]
        display_text = self.image_groups_listbox.get(selected_index)
        group_name = display_text.split(" (")[0]

        if group_name not in self.image_groups:
            return

        # 清空当前参考列表
        self.reference_images = []
        self.selected_ref_indices = []

        # 加载图像组中的图像
        group_paths = self.image_groups[group_name]
        for path in group_paths:
            if os.path.exists(path):
                try:
                    with open(path, 'rb') as f:
                        img_data = f.read()
                        idx = len(self.reference_images)
                        self.reference_images.append({
                            "path": path,
                            "data": img_data,
                            "thumbnail": None
                        })
                        self.selected_ref_indices.append(idx)  # 自动选中
                except Exception as e:
                    print(f"加载图像失败 {path}: {e}")

        self.save_reference_images()
        self.refresh_reference_display()
        messagebox.showinfo("成功", f"已加载图像组 '{group_name}'\n共 {len(self.reference_images)} 张图像")

    def delete_image_group(self):
        """删除选中的图像组"""
        selected_indices = self.image_groups_listbox.curselection()
        if not selected_indices:
            messagebox.showinfo("提示", "请先选中要删除的图像组")
            return

        selected_index = selected_indices[0]
        display_text = self.image_groups_listbox.get(selected_index)
        group_name = display_text.split(" (")[0]

        confirm = messagebox.askyesno(
            "确认删除",
            f"确定要删除图像组 '{group_name}' 吗？"
        )

        if confirm:
            del self.image_groups[group_name]
            self.save_image_groups_data()
            self.refresh_image_groups_list()
            messagebox.showinfo("成功", f"图像组 '{group_name}' 已删除")

    def refresh_image_groups_list(self):
        """刷新图像组列表显示"""
        self.image_groups_listbox.delete(0, tk.END)
        for group_name in sorted(self.image_groups.keys()):
            img_count = len(self.image_groups[group_name])
            display_text = f"{group_name} ({img_count})"
            self.image_groups_listbox.insert(tk.END, display_text)

    # ========== 预设管理方法 ==========
    def get_current_preset_data(self):
        """获取当前所有设置数据（不包括工作目录）"""
        # 获取当前描述文本
        description = self.description_text.get("1.0", tk.END).strip()
        if description.startswith("在这里输入"):
            description = ""

        return {
            "api_key": self.api_key,
            "api_base_url": self.api_base_url,
            "model_name": self.model_name,
            # models_list 不保存到预设/会话，只保存在 config.json
            "description": description,
            "selected_tags": self.selected_tags,
            "size": self.size_var.get(),
            "tags_list": self.tags_list,
            "tag_groups": self.tag_groups
        }

    def apply_preset_data(self, preset_data):
        """应用预设数据到当前界面（不包括工作目录）"""
        # 应用API设置
        self.api_key = preset_data.get("api_key", "")
        self.api_base_url = preset_data.get("api_base_url", "https://api.sydney-ai.com/v1")
        self.model_name = preset_data.get("model_name", "dall-e-3")
        # models_list 只从 config.json 加载，不从预设/会话中覆盖

        # 更新API界面
        self.api_base_url_entry.delete(0, tk.END)
        self.api_base_url_entry.insert(0, self.api_base_url)

        self.api_key_entry.delete(0, tk.END)
        if self.api_key:
            self.api_key_entry.insert(0, self.api_key)

        self.model_var.set(self.model_name)
        self.refresh_model_combo()

        # 重新设置客户端
        if self.api_key and self.api_base_url:
            try:
                self.client = OpenAI(
                    api_key=self.api_key,
                    base_url=self.api_base_url
                )
                self.api_status_label.config(text="状态: 已连接 ✓", foreground="green")
            except Exception as e:
                print(f"连接API失败: {e}")
                self.api_status_label.config(text="状态: 连接失败", foreground="red")

        # 应用描述
        description = preset_data.get("description", "")
        self.description_text.delete("1.0", tk.END)
        if description:
            self.description_text.insert("1.0", description)
        else:
            self.description_text.insert(tk.END, "在这里输入图像描述...\n\n例如：一只可爱的橘色猫咪坐在窗台上看着外面的雪景")

        # 应用尺寸
        size = preset_data.get("size", "1024x1024")
        self.size_var.set(size)

        # 应用标签列表
        self.tags_list = preset_data.get("tags_list", [])
        self.refresh_tags_list()

        # 应用标签组
        self.tag_groups = preset_data.get("tag_groups", {})
        self.refresh_tag_groups_list()

        # 应用选中的标签
        selected_tags = preset_data.get("selected_tags", [])
        self.tags_listbox.selection_clear(0, tk.END)
        for i, tag in enumerate(self.tags_list):
            if tag in selected_tags:
                self.tags_listbox.selection_set(i)
        self.apply_selected_tags()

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
            text="预设会保存以下内容：API配置、模型、描述文本、标签、尺寸等（不包括工作目录）",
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


def main():
    """主程序入口（支持命令行参数）"""
    import sys

    # 检查是否有命令行参数传入工作目录
    workdir = None
    if len(sys.argv) > 1:
        workdir = sys.argv[1]

    root = tk.Tk()
    app = ImageGeneratorApp(root, workdir=workdir)
    root.mainloop()


def launch_with_workdir(workdir=None):
    """
    便于外部Python脚本调用的启动函数

    参数:
        workdir (str, optional): 工作目录路径。如果提供，将自动设置并加载01_Concepts文件夹中的图片。

    用法示例:
        # 在其他Python脚本中导入并使用
        from 03ImageGenerator import launch_with_workdir

        # 不带工作目录启动
        launch_with_workdir()

        # 带工作目录启动
        launch_with_workdir("C:/Projects/MyAsset")

        # 或者使用变量
        project_path = "C:/Projects/MyAsset"
        launch_with_workdir(project_path)
    """
    root = tk.Tk()
    app = ImageGeneratorApp(root, workdir=workdir)
    root.mainloop()


if __name__ == "__main__":
    main()
