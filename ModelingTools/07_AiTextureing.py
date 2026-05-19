"""
AI Texture Generator Tool
基于 Tripo3D API 的纹理生成工具
功能：
- 模型上传和导入
- 纹理生成（文本/图片提示词）
- 支持纹理和PBR贴图生成
- 从GLB模型中提取纹理功能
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
import struct
import base64
import boto3
from botocore.client import Config
import subprocess
import numpy as np


class TextureGeneratorApp:
    """AI 纹理生成应用"""

    def __init__(self, root):
        self.root = root
        self.root.title("曲径 - AI贴图生成")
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

        # Blender 配置
        self.blender_path = ""

        # 配置文件
        self.config_file = "texture_generator_config.json"
        self.history_file = "texture_generator_history.json"

        # 当前模型状态
        self.current_model_path = None
        self.current_model_data = None
        self.current_model_token = None
        self.current_task_id = None
        self.current_task_status = None
        self.task_history = []  # 任务历史

        # 工作目录管理
        self.current_workdir = None  # 当前工作目录（不持久化）
        self.concept_images = []  # 从01_Concepts加载的图片列表 [{path, data, thumbnail}, ...]
        self.selected_concept_index = None  # 选中的concept图片索引
        self.photo_references = []  # 保持PhotoImage对象引用，防止垃圾回收

        # 加载配置
        self.load_config()
        self.load_history()

        # 创建界面
        self.setup_ui()

        # 应用保存的设置
        self.apply_saved_settings()

        # 设置窗口关闭时保存配置
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def setup_ui(self):
        """创建用户界面"""
        # Header栏 - 67px高，白底，贯通左右
        header_frame = tk.Frame(self.root, height=67, bg='white')
        header_frame.pack(fill=tk.X, side=tk.TOP)
        header_frame.pack_propagate(False)

        # 左侧：职能文字标签
        func_label = tk.Label(header_frame, text="AI贴图",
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

        # 左侧面板：配置区
        left_panel = ttk.Frame(main_container)
        main_container.add(left_panel, weight=1)

        # 中间面板：状态区
        middle_panel = ttk.Frame(main_container)
        main_container.add(middle_panel, weight=1)

        # 右侧面板：历史区
        right_panel = ttk.Frame(main_container)
        main_container.add(right_panel, weight=1)

        # ========== 左侧面板 ==========
        self.setup_api_section(left_panel)
        self.setup_workdir_section(left_panel)
        self.setup_model_section(left_panel)
        self.setup_texture_section(left_panel)

        # ========== 中间面板 ==========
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

        ttk.Button(api_frame, text="保存", command=self.set_api_key).grid(row=0, column=2, padx=5)

        # 连接状态
        initial_status = "状态: 已配置" if self.api_key else "状态: 未配置"
        initial_color = "green" if self.api_key else "red"
        self.api_status_label = ttk.Label(api_frame, text=initial_status, foreground=initial_color)
        self.api_status_label.grid(row=1, column=0, columnspan=3, sticky=tk.W, pady=5)

        # Blender 路径配置
        ttk.Label(api_frame, text="Blender路径:").grid(row=2, column=0, sticky=tk.W, pady=5)

        self.blender_path_entry = ttk.Entry(api_frame, width=40)
        self.blender_path_entry.grid(row=2, column=1, sticky=tk.EW, padx=5)
        if self.blender_path:
            self.blender_path_entry.insert(0, self.blender_path)

        btn_frame = ttk.Frame(api_frame)
        btn_frame.grid(row=2, column=2, padx=5)
        ttk.Button(btn_frame, text="浏览", command=self.browse_blender_path, width=6).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="保存", command=self.set_blender_path, width=6).pack(side=tk.LEFT, padx=2)

        # Blender状态
        initial_blender_status = "状态: 已配置" if self.blender_path else "状态: 自动查找"
        initial_blender_color = "green" if self.blender_path else "gray"
        self.blender_status_label = ttk.Label(api_frame, text=initial_blender_status, foreground=initial_blender_color)
        self.blender_status_label.grid(row=3, column=0, columnspan=3, sticky=tk.W, pady=5)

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
            text="提示: 设置后会从04_UV加载obj模型，从01_Concepts加载图片",
            foreground="gray",
            font=("Arial", 8),
            wraplength=400
        )
        tip_label.grid(row=2, column=0, columnspan=3, sticky=tk.W, pady=2)

        workdir_frame.columnconfigure(1, weight=1)

    def setup_model_section(self, parent):
        """模型上传区"""
        model_frame = ttk.LabelFrame(parent, text="模型上传", padding=10)
        model_frame.pack(fill=tk.X, padx=5, pady=5)

        # 选择上传模型
        btn_frame = ttk.Frame(model_frame)
        btn_frame.pack(fill=tk.X, pady=5)

        ttk.Button(btn_frame, text="选择模型", command=self.select_model).pack(side=tk.LEFT, padx=5)
        self.upload_model_btn = ttk.Button(btn_frame, text="上传到Tripo3D",
                                           command=self.upload_model, state=tk.DISABLED)
        self.upload_model_btn.pack(side=tk.LEFT, padx=5)

        # 合并物体选项
        self.merge_objects_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(btn_frame, text="合并所有物体", variable=self.merge_objects_var).pack(side=tk.LEFT, padx=5)

        # 模型信息显示
        self.model_info_label = ttk.Label(model_frame, text="未选择模型", foreground="gray")
        self.model_info_label.pack(pady=5)

        # 上传状态
        self.upload_status_label = ttk.Label(model_frame, text="", foreground="blue")
        self.upload_status_label.pack(pady=5)

        # Concepts图片预览区
        preview_label_frame = ttk.LabelFrame(model_frame, text="Concepts图片预览", padding=5)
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

    def setup_texture_section(self, parent):
        """纹理生成配置区"""
        tex_frame = ttk.LabelFrame(parent, text="纹理生成配置", padding=10)
        tex_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        row = 0

        # 模型版本选择
        ttk.Label(tex_frame, text="模型版本:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self.model_version_var = tk.StringVar(value="v3.0-20250812")
        version_combo = ttk.Combobox(tex_frame, textvariable=self.model_version_var,
                                     values=["v3.0-20250812", "v2.5-20250123", "v2.0-20240919"],
                                     state="readonly", width=20)
        version_combo.grid(row=row, column=1, sticky=tk.EW, padx=5, pady=5)
        row += 1

        # 提示词类型选择
        ttk.Label(tex_frame, text="提示词类型:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self.prompt_type_var = tk.StringVar(value="text")
        prompt_type_frame = ttk.Frame(tex_frame)
        prompt_type_frame.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)
        ttk.Radiobutton(prompt_type_frame, text="文本", variable=self.prompt_type_var,
                       value="text", command=self.toggle_prompt_type).pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(prompt_type_frame, text="图片", variable=self.prompt_type_var,
                       value="image", command=self.toggle_prompt_type).pack(side=tk.LEFT, padx=5)
        row += 1

        # 文本提示词
        ttk.Label(tex_frame, text="文本提示词:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self.text_prompt_text = scrolledtext.ScrolledText(tex_frame, height=3, wrap=tk.WORD, font=("Arial", 9))
        self.text_prompt_text.grid(row=row, column=1, sticky=tk.EW, padx=5, pady=5)
        self.text_prompt_text.insert(tk.END, "wood texture, high quality")
        row += 1

        # 图片提示词
        ttk.Label(tex_frame, text="图片提示词:").grid(row=row, column=0, sticky=tk.W, pady=5)
        image_prompt_frame = ttk.Frame(tex_frame)
        image_prompt_frame.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)
        self.select_prompt_image_btn = ttk.Button(image_prompt_frame, text="选择图片",
                                                  command=self.select_prompt_image, state=tk.DISABLED)
        self.select_prompt_image_btn.pack(side=tk.LEFT, padx=2)
        self.upload_concept_as_prompt_btn = ttk.Button(image_prompt_frame, text="上传当前",
                                                       command=self.upload_current_concept_as_prompt, state=tk.DISABLED)
        self.upload_concept_as_prompt_btn.pack(side=tk.LEFT, padx=2)
        self.prompt_image_label = ttk.Label(image_prompt_frame, text="未选择", foreground="gray")
        self.prompt_image_label.pack(side=tk.LEFT, padx=5)
        self.prompt_image_path = None
        self.prompt_image_token = None
        row += 1

        # 风格参考图（可选）
        ttk.Label(tex_frame, text="风格参考:").grid(row=row, column=0, sticky=tk.W, pady=5)
        style_frame = ttk.Frame(tex_frame)
        style_frame.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)
        ttk.Button(style_frame, text="选择图片", command=self.select_style_image).pack(side=tk.LEFT, padx=2)
        self.upload_concept_as_style_btn = ttk.Button(style_frame, text="上传当前",
                                                      command=self.upload_current_concept_as_style, state=tk.DISABLED)
        self.upload_concept_as_style_btn.pack(side=tk.LEFT, padx=2)
        self.style_image_label = ttk.Label(style_frame, text="未选择（可选）", foreground="gray")
        self.style_image_label.pack(side=tk.LEFT, padx=5)
        self.style_image_path = None
        self.style_image_token = None
        row += 1

        # PBR和纹理选项
        ttk.Label(tex_frame, text="生成选项:").grid(row=row, column=0, sticky=tk.W, pady=5)
        options_frame = ttk.Frame(tex_frame)
        options_frame.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)
        self.texture_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(options_frame, text="生成纹理", variable=self.texture_var).pack(side=tk.LEFT, padx=5)
        self.pbr_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(options_frame, text="生成PBR", variable=self.pbr_var).pack(side=tk.LEFT, padx=5)
        row += 1

        # 纹理质量
        ttk.Label(tex_frame, text="纹理质量:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self.texture_quality_var = tk.StringVar(value="standard")
        quality_combo = ttk.Combobox(tex_frame, textvariable=self.texture_quality_var,
                                     values=["standard", "detailed"],
                                     state="readonly", width=20)
        quality_combo.grid(row=row, column=1, sticky=tk.EW, padx=5, pady=5)
        row += 1

        # 纹理对齐
        ttk.Label(tex_frame, text="纹理对齐:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self.texture_alignment_var = tk.StringVar(value="original_image")
        align_combo = ttk.Combobox(tex_frame, textvariable=self.texture_alignment_var,
                                   values=["original_image", "geometry"],
                                   state="readonly", width=20)
        align_combo.grid(row=row, column=1, sticky=tk.EW, padx=5, pady=5)
        row += 1

        # 其他选项
        ttk.Label(tex_frame, text="其他选项:").grid(row=row, column=0, sticky=tk.W, pady=5)
        other_options_frame = ttk.Frame(tex_frame)
        other_options_frame.grid(row=row, column=1, sticky=tk.W, padx=5, pady=5)
        self.bake_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(other_options_frame, text="烘焙纹理", variable=self.bake_var).pack(side=tk.LEFT, padx=5)
        row += 1

        # 随机种子
        ttk.Label(tex_frame, text="随机种子:").grid(row=row, column=0, sticky=tk.W, pady=5)
        self.texture_seed_var = tk.StringVar(value="")
        ttk.Entry(tex_frame, textvariable=self.texture_seed_var, width=20).grid(
            row=row, column=1, sticky=tk.W, padx=5, pady=5)
        row += 1

        # 生成按钮
        self.generate_btn = ttk.Button(
            tex_frame,
            text="生成纹理",
            command=self.generate_texture,
            state=tk.DISABLED
        )
        self.generate_btn.grid(row=row, column=0, columnspan=2, sticky=tk.EW, pady=15, padx=5)

        tex_frame.columnconfigure(1, weight=1)

    def setup_status_section(self, parent):
        """任务状态区"""
        status_frame = ttk.LabelFrame(parent, text="任务状态和日志", padding=10)
        status_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 任务信息显示
        info_frame = ttk.Frame(status_frame)
        info_frame.pack(fill=tk.X)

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
        ttk.Label(status_frame, text="操作日志:", font=("Arial", 9, "bold")).pack(anchor=tk.W, pady=(10, 5))
        self.log_text = scrolledtext.ScrolledText(status_frame, height=25, wrap=tk.WORD, font=("Courier", 8))
        self.log_text.pack(fill=tk.BOTH, expand=True)

        info_frame.columnconfigure(1, weight=1)

    def setup_history_section(self, parent):
        """历史记录区"""
        history_frame = ttk.LabelFrame(parent, text="历史记录和操作", padding=10)
        history_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 操作按钮
        btn_frame = ttk.Frame(history_frame)
        btn_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Button(btn_frame, text="刷新列表", command=self.refresh_history).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="下载模型", command=self.download_selected_model).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="添加PBR", command=self.add_pbr_to_task).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="提取纹理", command=self.extract_textures).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="整理贴图", command=self.organize_textures).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="合并法线", command=self.merge_normal_maps).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="提取通道", command=self.extract_channels).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="清空历史", command=self.clear_history).pack(side=tk.LEFT, padx=2)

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
        self.saved_settings = None  # 保存加载的设置，在UI创建后应用
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.api_key = config.get("api_key", "")
                    self.blender_path = config.get("blender_path", "")
                    # 保存设置以便在UI创建后应用
                    self.saved_settings = config.get("settings", {})
            except Exception as e:
                print(f"加载配置失败: {e}")

    def apply_saved_settings(self):
        """应用保存的设置到UI"""
        if not self.saved_settings:
            return

        try:
            # 应用模型版本
            if "model_version" in self.saved_settings:
                self.model_version_var.set(self.saved_settings["model_version"])

            # 应用提示词类型
            if "prompt_type" in self.saved_settings:
                self.prompt_type_var.set(self.saved_settings["prompt_type"])
                self.toggle_prompt_type()  # 更新UI状态

            # 应用文本提示词
            if "text_prompt" in self.saved_settings:
                self.text_prompt_text.delete("1.0", tk.END)
                self.text_prompt_text.insert(tk.END, self.saved_settings["text_prompt"])

            # 应用纹理和PBR选项
            if "texture" in self.saved_settings:
                self.texture_var.set(self.saved_settings["texture"])
            if "pbr" in self.saved_settings:
                self.pbr_var.set(self.saved_settings["pbr"])

            # 应用纹理质量
            if "texture_quality" in self.saved_settings:
                self.texture_quality_var.set(self.saved_settings["texture_quality"])

            # 应用纹理对齐
            if "texture_alignment" in self.saved_settings:
                self.texture_alignment_var.set(self.saved_settings["texture_alignment"])

            # 应用烘焙选项
            if "bake" in self.saved_settings:
                self.bake_var.set(self.saved_settings["bake"])

            # 应用随机种子
            if "texture_seed" in self.saved_settings:
                self.texture_seed_var.set(self.saved_settings["texture_seed"])

            self.log_message("已加载上次使用的设置")

        except Exception as e:
            print(f"应用保存的设置失败: {e}")

    def save_config(self):
        """保存配置到文件"""
        try:
            config = {
                "api_key": self.api_key,
                "api_base_url": self.api_base_url,
                "blender_path": self.blender_path,
                # 保存用户设置
                "settings": {
                    "model_version": self.model_version_var.get(),
                    "prompt_type": self.prompt_type_var.get(),
                    "text_prompt": self.text_prompt_text.get("1.0", tk.END).strip(),
                    "texture": self.texture_var.get(),
                    "pbr": self.pbr_var.get(),
                    "texture_quality": self.texture_quality_var.get(),
                    "texture_alignment": self.texture_alignment_var.get(),
                    "bake": self.bake_var.get(),
                    "texture_seed": self.texture_seed_var.get()
                }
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

    def browse_blender_path(self):
        """浏览并选择Blender可执行文件"""
        file_path = filedialog.askopenfilename(
            title="选择Blender可执行文件",
            filetypes=[
                ("Blender可执行文件", "blender.exe"),
                ("可执行文件", "*.exe"),
                ("所有文件", "*.*")
            ],
            initialdir="C:\\Program Files\\Blender Foundation"
        )

        if file_path:
            self.blender_path_entry.delete(0, tk.END)
            self.blender_path_entry.insert(0, file_path)
            self.log_message(f"已选择Blender路径: {file_path}")

    def set_blender_path(self):
        """保存Blender路径"""
        blender_path = self.blender_path_entry.get().strip()

        # 清理路径：移除末尾的反斜杠或斜杠
        blender_path = blender_path.rstrip('/\\')

        if blender_path and not os.path.exists(blender_path):
            messagebox.showwarning("警告", "选择的Blender路径不存在")
            return

        self.blender_path = blender_path
        self.save_config()

        if blender_path:
            self.blender_status_label.config(text="状态: 已配置", foreground="green")
            messagebox.showinfo("成功", "Blender路径已保存")
            self.log_message(f"Blender路径已保存: {blender_path}")
        else:
            self.blender_status_label.config(text="状态: 自动查找", foreground="gray")
            messagebox.showinfo("成功", "已清除Blender路径，将自动查找")
            self.log_message("已清除Blender路径配置")

    def log_message(self, message):
        """添加日志信息"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}\n"
        self.log_text.insert(tk.END, log_entry)
        self.log_text.see(tk.END)

    def toggle_prompt_type(self):
        """切换提示词类型"""
        if self.prompt_type_var.get() == "text":
            self.text_prompt_text.config(state=tk.NORMAL)
            self.select_prompt_image_btn.config(state=tk.DISABLED)
        else:
            self.text_prompt_text.config(state=tk.DISABLED)
            self.select_prompt_image_btn.config(state=tk.NORMAL)

    # ========== 模型处理 ==========
    def select_model(self):
        """选择模型文件"""
        file_path = filedialog.askopenfilename(
            title="选择3D模型",
            filetypes=[
                ("3D模型文件", "*.glb *.fbx *.obj *.stl"),
                ("所有文件", "*.*")
            ]
        )

        if not file_path:
            return

        try:
            # 读取文件
            with open(file_path, 'rb') as f:
                self.current_model_data = f.read()

            self.current_model_path = file_path

            # 显示信息
            file_name = os.path.basename(file_path)
            file_size = len(self.current_model_data) / 1024  # KB
            self.model_info_label.config(
                text=f"已选择: {file_name} ({file_size:.1f} KB)",
                foreground="green"
            )

            # 启用上传按钮
            self.upload_model_btn.config(state=tk.NORMAL)

            self.log_message(f"已选择模型: {file_name}")

        except Exception as e:
            messagebox.showerror("错误", f"读取模型失败:\n{str(e)}")
            self.log_message(f"错误: 读取模型失败 - {str(e)}")

    def upload_model(self):
        """上传模型到 Tripo3D（使用STS方式）"""
        if not self.api_key:
            messagebox.showwarning("警告", "请先设置 API Key")
            return

        if not self.current_model_data:
            messagebox.showwarning("警告", "请先选择模型")
            return

        self.log_message("开始上传模型到 Tripo3D...")
        self.upload_status_label.config(text="上传中...", foreground="blue")
        self.upload_model_btn.config(state=tk.DISABLED)

        # 在线程中上传
        threading.Thread(target=self._upload_model_thread, daemon=True).start()

    def _upload_model_thread(self):
        """上传模型线程（使用STS方式）"""
        try:
            # 检查是否需要合并物体
            model_path_to_upload = self.current_model_path
            model_data_to_upload = self.current_model_data
            merged_temp_file = None

            if self.merge_objects_var.get():
                self.log_message("=== 开始合并物体 ===")
                merged_path = self._merge_objects_in_model(self.current_model_path)

                if merged_path and os.path.exists(merged_path):
                    # 读取合并后的文件
                    with open(merged_path, 'rb') as f:
                        model_data_to_upload = f.read()

                    model_path_to_upload = merged_path
                    merged_temp_file = merged_path  # 记录临时文件，上传后删除
                    self.log_message(f"✓ 使用合并后的模型: {os.path.basename(merged_path)}")
                else:
                    self.log_message("警告: 合并失败，使用原始模型")
                    self.root.after(0, lambda: messagebox.showwarning(
                        "合并失败",
                        "物体合并失败，将使用原始模型上传\n\n请检查Blender是否正确安装"
                    ))

            file_name = os.path.basename(model_path_to_upload)
            file_ext = os.path.splitext(file_name)[1].lower().replace('.', '')

            self.log_message(f"准备上传模型: {file_name}")
            self.log_message(f"文件大小: {len(model_data_to_upload)} bytes")
            self.log_message(f"文件格式: {file_ext}")

            # 第一步：获取STS Token
            self.log_message("第1步: 获取STS上传凭证...")
            token_url = f"{self.api_base_url}/upload/sts/token"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            token_data = {
                "format": file_ext  # obj, glb, fbx, stl
            }

            response = requests.post(token_url, headers=headers, json=token_data, timeout=30)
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

            self.log_message(f"✓ 获取STS凭证成功")
            self.log_message(f"  resource_uri: {resource_uri}")
            self.log_message(f"  bucket: {resource_bucket}")

            # 第二步：使用boto3上传到S3
            self.log_message("第2步: 上传文件到S3...")

            # 创建S3客户端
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

            # 上传文件
            s3_client.put_object(
                Bucket=resource_bucket,
                Key=resource_uri,
                Body=model_data_to_upload
            )

            self.log_message(f"✓ 文件上传到S3成功")

            # 删除临时合并文件
            if merged_temp_file and os.path.exists(merged_temp_file):
                try:
                    os.remove(merged_temp_file)
                    self.log_message(f"已清理临时文件: {os.path.basename(merged_temp_file)}")
                except Exception as e:
                    self.log_message(f"清理临时文件失败: {str(e)}")

            # 第三步：导入模型
            self.log_message("第3步: 创建导入任务...")
            self._import_model(resource_uri)

        except Exception as e:
            # 清理临时文件
            if merged_temp_file and os.path.exists(merged_temp_file):
                try:
                    os.remove(merged_temp_file)
                    self.log_message(f"已清理临时文件")
                except:
                    pass

            self.root.after(0, lambda: self.upload_status_label.config(
                text="上传失败",
                foreground="red"
            ))
            self.root.after(0, lambda: messagebox.showerror("错误", f"上传失败:\n{str(e)}"))
            self.log_message(f"错误: 上传失败 - {str(e)}")
        finally:
            self.root.after(0, lambda: self.upload_model_btn.config(state=tk.NORMAL))

    def _import_model(self, resource_uri):
        """导入模型到Tripo3D"""
        try:
            url = f"{self.api_base_url}/task"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            # 构建导入请求
            data = {
                "type": "import_model",
                "file": {
                    "object": {
                        "bucket": "tripo-data",
                        "key": resource_uri
                    }
                }
            }

            self.log_message("=== 导入模型API请求数据 ===")
            self.log_message(json.dumps(data, indent=2, ensure_ascii=False))
            self.log_message("=== 请求数据结束 ===")

            # 发送请求
            response = requests.post(url, headers=headers, json=data, timeout=30)
            response_data = response.json()

            if response.status_code == 200 and response_data.get("code") == 0:
                task_id = response_data["data"]["task_id"]
                self.current_task_id = task_id
                self.current_model_token = task_id  # 导入任务的task_id可以作为original_model_task_id使用

                self.root.after(0, lambda: self.upload_status_label.config(
                    text=f"导入成功! Task ID: {task_id[:20]}...",
                    foreground="green"
                ))
                self.root.after(0, lambda: self.generate_btn.config(state=tk.NORMAL))
                self.log_message(f"模型导入成功, Task ID: {task_id}")

                # 开始轮询导入任务状态
                self._poll_import_status(task_id)
            else:
                error_msg = response_data.get("message", "未知错误")
                raise Exception(f"导入失败: {error_msg}")

        except Exception as e:
            self.root.after(0, lambda: self.upload_status_label.config(
                text="导入失败",
                foreground="red"
            ))
            self.root.after(0, lambda: messagebox.showerror("错误", f"导入失败:\n{str(e)}"))
            self.log_message(f"错误: 导入失败 - {str(e)}")

    def _poll_import_status(self, task_id):
        """轮询导入任务状态"""
        try:
            url = f"{self.api_base_url}/task/{task_id}"
            headers = {
                "Authorization": f"Bearer {self.api_key}"
            }

            response = requests.get(url, headers=headers, timeout=30)
            response_data = response.json()

            if response.status_code == 200 and response_data.get("code") == 0:
                task_data = response_data["data"]
                status = task_data["status"]

                self.log_message(f"导入任务状态: {status}")

                if status == "success":
                    self.log_message("模型导入完成！可以开始生成纹理了")
                    # 保存到历史
                    task_info = {
                        "task_id": task_id,
                        "timestamp": datetime.now().isoformat(),
                        "status": status,
                        "type": "import_model",
                        "output": task_data.get("output", {}),
                        "model_name": os.path.basename(self.current_model_path)
                    }
                    self.task_history.insert(0, task_info)
                    self.save_history()
                    self.refresh_history()
                elif status == "failed":
                    # 输出完整的任务数据以诊断问题
                    self.log_message("=== 导入任务失败 - 完整响应数据 ===")
                    self.log_message(json.dumps(task_data, indent=2, ensure_ascii=False))
                    self.log_message("=== 响应数据结束 ===")

                    error_msg = task_data.get('error', '未知错误')
                    self.log_message(f"导入任务失败: {error_msg}")

                    # 弹出错误提示
                    self.root.after(0, lambda: messagebox.showerror(
                        "模型导入失败",
                        f"模型导入失败: {error_msg}\n\n请检查模型文件是否符合要求：\n" +
                        "- 支持格式: GLB, FBX, OBJ, STL\n" +
                        "- 确保模型有UV映射\n" +
                        "- 建议尝试GLB格式\n\n" +
                        "详细信息请查看日志"
                    ))
                else:
                    # 继续轮询
                    threading.Timer(2.0, lambda: self._poll_import_status(task_id)).start()
            else:
                raise Exception(f"查询状态失败: {response_data.get('message', '未知错误')}")

        except Exception as e:
            self.log_message(f"错误: 查询导入状态失败 - {str(e)}")

    def select_prompt_image(self):
        """选择提示词图片"""
        file_path = filedialog.askopenfilename(
            title="选择提示词图片",
            filetypes=[
                ("图像文件", "*.png *.jpg *.jpeg *.webp"),
                ("所有文件", "*.*")
            ]
        )

        if not file_path:
            return

        try:
            self.prompt_image_path = file_path
            file_name = os.path.basename(file_path)
            self.prompt_image_label.config(text=file_name, foreground="green")
            self.log_message(f"已选择提示词图片: {file_name}")

            # 上传图片
            self._upload_prompt_image()

        except Exception as e:
            messagebox.showerror("错误", f"选择图片失败:\n{str(e)}")

    def _upload_prompt_image(self):
        """上传提示词图片"""
        threading.Thread(target=self._upload_image_thread,
                        args=(self.prompt_image_path, "prompt"),
                        daemon=True).start()

    def select_style_image(self):
        """选择风格参考图片"""
        file_path = filedialog.askopenfilename(
            title="选择风格参考图片",
            filetypes=[
                ("图像文件", "*.png *.jpg *.jpeg *.webp"),
                ("所有文件", "*.*")
            ]
        )

        if not file_path:
            return

        try:
            self.style_image_path = file_path
            file_name = os.path.basename(file_path)
            self.style_image_label.config(text=file_name, foreground="green")
            self.log_message(f"已选择风格图片: {file_name}")

            # 上传图片
            self._upload_style_image()

        except Exception as e:
            messagebox.showerror("错误", f"选择图片失败:\n{str(e)}")

    def _upload_style_image(self):
        """上传风格图片"""
        threading.Thread(target=self._upload_image_thread,
                        args=(self.style_image_path, "style"),
                        daemon=True).start()

    def upload_current_concept_as_prompt(self):
        """上传当前选中的Concepts图片作为提示词图片"""
        if self.selected_concept_index is None:
            messagebox.showwarning("警告", "请先在Concepts图片预览中选择一张图片")
            return

        if self.selected_concept_index >= len(self.concept_images):
            messagebox.showerror("错误", "选中的图片索引无效")
            return

        img_ref = self.concept_images[self.selected_concept_index]
        file_name = os.path.basename(img_ref["path"])

        self.log_message(f"使用Concepts图片作为提示词: {file_name}")
        self.prompt_image_label.config(text=f"Concepts: {file_name}", foreground="blue")

        # 直接使用图片数据上传
        threading.Thread(target=self._upload_image_data_thread,
                        args=(img_ref["data"], img_ref["path"], "prompt"),
                        daemon=True).start()

    def upload_current_concept_as_style(self):
        """上传当前选中的Concepts图片作为风格参考图片"""
        if self.selected_concept_index is None:
            messagebox.showwarning("警告", "请先在Concepts图片预览中选择一张图片")
            return

        if self.selected_concept_index >= len(self.concept_images):
            messagebox.showerror("错误", "选中的图片索引无效")
            return

        img_ref = self.concept_images[self.selected_concept_index]
        file_name = os.path.basename(img_ref["path"])

        self.log_message(f"使用Concepts图片作为风格参考: {file_name}")
        self.style_image_label.config(text=f"Concepts: {file_name}", foreground="blue")

        # 直接使用图片数据上传
        threading.Thread(target=self._upload_image_data_thread,
                        args=(img_ref["data"], img_ref["path"], "style"),
                        daemon=True).start()

    def _upload_image_data_thread(self, image_data, image_path, image_type):
        """使用已加载的图片数据上传（用于Concepts图片）"""
        try:
            # 验证图片数据不为空
            if not image_data or len(image_data) == 0:
                raise Exception(f"图片数据为空: {image_path}")

            file_name = os.path.basename(image_path)
            file_ext = os.path.splitext(file_name)[1].lower().replace('.', '')

            # 映射文件扩展名到API支持的格式
            format_map = {
                'jpg': 'jpeg',
                'jpeg': 'jpeg',
                'png': 'png',
                'webp': 'webp'
            }
            image_format = format_map.get(file_ext, 'jpeg')

            self.log_message(f"开始上传Concepts图片: {file_name} (格式: {image_format}, 大小: {len(image_data)} bytes)")

            # 第一步：获取STS Token
            token_url = f"{self.api_base_url}/upload/sts/token"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            token_data = {
                "format": image_format
            }

            response = requests.post(token_url, headers=headers, json=token_data, timeout=30)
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

            # 第二步：使用boto3上传到S3
            self.log_message(f"第2步: 上传图片到S3...")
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
                Body=image_data,
                ContentType=content_type,
                ContentLength=len(image_data)
            )

            # 验证上传成功
            if response.get('ResponseMetadata', {}).get('HTTPStatusCode') != 200:
                raise Exception(f"S3上传失败: {response}")

            self.log_message(f"✓ Concepts图片上传成功 (大小: {len(image_data)} bytes, Content-Type: {content_type})")

            # 保存token
            image_token = resource_uri

            if image_type == "prompt":
                self.prompt_image_token = image_token
                self.prompt_image_path = image_path
                self.log_message(f"提示词图片设置成功, Token: {image_token[:50]}...")
            else:  # style
                self.style_image_token = image_token
                self.style_image_path = image_path
                self.log_message(f"风格图片设置成功, Token: {image_token[:50]}...")

        except Exception as e:
            self.log_message(f"错误: Concepts图片上传失败 - {str(e)}")
            # 恢复标签状态
            if image_type == "prompt":
                self.root.after(0, lambda: self.prompt_image_label.config(text="上传失败", foreground="red"))
            else:
                self.root.after(0, lambda: self.style_image_label.config(text="上传失败", foreground="red"))

    def _upload_image_thread(self, image_path, image_type):
        """上传图像线程（使用STS方式）"""
        try:
            with open(image_path, 'rb') as f:
                image_data = f.read()

            # 验证图片数据不为空
            if not image_data or len(image_data) == 0:
                raise Exception(f"图片文件为空或无法读取: {image_path}")

            file_name = os.path.basename(image_path)
            file_ext = os.path.splitext(file_name)[1].lower().replace('.', '')

            # 映射文件扩展名到API支持的格式
            format_map = {
                'jpg': 'jpeg',
                'jpeg': 'jpeg',
                'png': 'png',
                'webp': 'webp'
            }
            image_format = format_map.get(file_ext, 'jpeg')

            self.log_message(f"开始上传图片: {file_name} (格式: {image_format}, 大小: {len(image_data)} bytes)")

            # 第一步：获取STS Token
            token_url = f"{self.api_base_url}/upload/sts/token"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            token_data = {
                "format": image_format
            }

            response = requests.post(token_url, headers=headers, json=token_data, timeout=30)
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

            # 第二步：使用boto3上传到S3
            self.log_message(f"第2步: 上传图片到S3...")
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

            # 上传到S3，添加Content-Type和ContentLength
            response = s3_client.put_object(
                Bucket=resource_bucket,
                Key=resource_uri,
                Body=image_data,
                ContentType=content_type,
                ContentLength=len(image_data)
            )

            # 验证上传成功
            if response.get('ResponseMetadata', {}).get('HTTPStatusCode') != 200:
                raise Exception(f"S3上传失败: {response}")

            self.log_message(f"✓ 图片上传到S3成功 (大小: {len(image_data)} bytes, Content-Type: {content_type})")

            # 第三步：获取image_token
            # 注意：根据API文档，上传图片后需要使用resource_uri作为file_token
            # 这里我们直接使用resource_uri作为token
            image_token = resource_uri

            if image_type == "prompt":
                self.prompt_image_token = image_token
                self.log_message(f"提示词图片上传成功, Token: {image_token[:50]}...")
            else:  # style
                self.style_image_token = image_token
                self.log_message(f"风格图片上传成功, Token: {image_token[:50]}...")

        except Exception as e:
            self.log_message(f"错误: 图片上传失败 - {str(e)}")

    # ========== 纹理生成 ==========
    def generate_texture(self):
        """生成纹理"""
        if not self.api_key:
            messagebox.showwarning("警告", "请先设置 API Key")
            return

        if not self.current_model_token:
            messagebox.showwarning("警告", "请先上传模型")
            return

        # 验证提示词
        prompt_type = self.prompt_type_var.get()
        if prompt_type == "text":
            text_prompt = self.text_prompt_text.get("1.0", tk.END).strip()
            if not text_prompt:
                messagebox.showwarning("警告", "请输入文本提示词")
                return
        else:  # image
            if not self.prompt_image_token:
                messagebox.showwarning("警告", "请先选择并上传提示词图片")
                return

        self.log_message("开始生成纹理...")
        self.generate_btn.config(state=tk.DISABLED, text="生成中...")
        self.progress_bar.start(10)
        self.task_status_label.config(text="处理中...", foreground="blue")

        # 在线程中生成
        threading.Thread(target=self._generate_texture_thread, daemon=True).start()

    def _generate_texture_thread(self):
        """生成纹理线程"""
        try:
            url = f"{self.api_base_url}/task"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            # 构建请求数据
            data = {
                "type": "texture_model",
                "original_model_task_id": self.current_model_token
            }

            # 添加提示词
            prompt_type = self.prompt_type_var.get()
            if prompt_type == "text":
                text_prompt = self.text_prompt_text.get("1.0", tk.END).strip()
                data["texture_prompt"] = {
                    "text": text_prompt
                }
                self.log_message(f"文本提示词: {text_prompt}")
            else:  # image
                data["texture_prompt"] = {
                    "image": {
                        "object": {
                            "bucket": "tripo-data",
                            "key": self.prompt_image_token
                        }
                    }
                }
                self.log_message(f"使用图片提示词: {self.prompt_image_token[:60]}...")

            # 添加风格图片（可选）
            if self.style_image_token:
                data["texture_prompt"]["style_image"] = {
                    "object": {
                        "bucket": "tripo-data",
                        "key": self.style_image_token
                    }
                }
                self.log_message(f"使用风格图片: {self.style_image_token[:60]}...")

            # 添加模型版本
            model_version = self.model_version_var.get()
            data["model_version"] = model_version
            self.log_message(f"模型版本: {model_version}")

            # 添加纹理和PBR选项
            data["texture"] = self.texture_var.get()
            data["pbr"] = self.pbr_var.get()
            self.log_message(f"生成纹理: {data['texture']}, 生成PBR: {data['pbr']}")

            # 添加纹理质量
            texture_quality = self.texture_quality_var.get()
            if texture_quality != "standard":
                data["texture_quality"] = texture_quality
                self.log_message(f"纹理质量: {texture_quality}")

            # 添加纹理对齐
            texture_alignment = self.texture_alignment_var.get()
            if texture_alignment != "original_image":
                data["texture_alignment"] = texture_alignment
                self.log_message(f"纹理对齐: {texture_alignment}")

            # 添加烘焙选项
            data["bake"] = self.bake_var.get()
            self.log_message(f"烘焙纹理: {data['bake']}")

            # 添加随机种子（可选）
            texture_seed_str = self.texture_seed_var.get().strip()
            if texture_seed_str and texture_seed_str.isdigit():
                data["texture_seed"] = int(texture_seed_str)
                self.log_message(f"随机种子: {texture_seed_str}")

            # 打印完整请求数据
            self.log_message("=== 完整API请求数据 ===")
            self.log_message(json.dumps(data, indent=2, ensure_ascii=False))
            self.log_message("=== 请求数据结束 ===")

            # 发送请求
            response = requests.post(url, headers=headers, json=data, timeout=30)
            response_data = response.json()

            if response.status_code == 200 and response_data.get("code") == 0:
                self.current_task_id = response_data["data"]["task_id"]

                self.root.after(0, lambda: self.task_id_label.config(text=self.current_task_id, foreground="blue"))
                self.log_message(f"任务创建成功, ID: {self.current_task_id}")

                # 开始轮询任务状态
                self._poll_task_status()
            else:
                error_msg = response_data.get("message", "未知错误")
                raise Exception(f"生成失败: {error_msg}")

        except Exception as e:
            self.root.after(0, lambda: self.progress_bar.stop())
            self.root.after(0, lambda: self.task_status_label.config(text="失败", foreground="red"))
            self.root.after(0, lambda: messagebox.showerror("错误", f"生成失败:\n{str(e)}"))
            self.log_message(f"错误: 生成失败 - {str(e)}")
            self.root.after(0, lambda: self.generate_btn.config(state=tk.NORMAL, text="生成纹理"))

    def _poll_task_status(self):
        """轮询任务状态"""
        try:
            url = f"{self.api_base_url}/task/{self.current_task_id}"
            headers = {
                "Authorization": f"Bearer {self.api_key}"
            }

            response = requests.get(url, headers=headers, timeout=30)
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
                    self.root.after(0, lambda: self.generate_btn.config(state=tk.NORMAL, text="生成纹理"))

                    # 保存任务信息到历史
                    task_info = {
                        "task_id": self.current_task_id,
                        "timestamp": datetime.now().isoformat(),
                        "status": status,
                        "output": task_data.get("output", {}),
                        "type": task_type,
                        "has_pbr": self.pbr_var.get(),
                        "original_model_task_id": self.current_model_token
                    }

                    self.task_history.insert(0, task_info)
                    self.save_history()
                    self.refresh_history()

                    # 打印完整的 output 内容
                    self.log_message("=== API 返回完整数据内容 ===")
                    self.log_message(json.dumps(task_data.get("output", {}), indent=2, ensure_ascii=False))
                    self.log_message("=== 输出信息结束 ===")

                    self.log_message("纹理生成完成! 可在历史记录中下载")
                    messagebox.showinfo("成功", "纹理生成完成!\n请在历史记录中下载")

                elif status == "failed":
                    # 任务失败
                    self.root.after(0, lambda: self.progress_bar.stop())
                    self.root.after(0, lambda: self.generate_btn.config(state=tk.NORMAL, text="生成纹理"))
                    self.log_message(f"任务失败: {task_data.get('error', '未知错误')}")
                    messagebox.showerror("失败", "纹理生成失败")

                else:
                    # 继续轮询
                    threading.Timer(3.0, self._poll_task_status).start()
            else:
                raise Exception(f"查询状态失败: {response_data.get('message', '未知错误')}")

        except Exception as e:
            self.log_message(f"错误: 查询状态失败 - {str(e)}")
            # 继续轮询
            threading.Timer(5.0, self._poll_task_status).start()

    # ========== 历史管理 ==========
    def refresh_history(self):
        """刷新历史列表"""
        self.history_listbox.delete(0, tk.END)

        for task in self.task_history:
            task_id = task.get("task_id", "Unknown")[:12]
            timestamp = task.get("timestamp", "")[:19]
            status = task.get("status", "Unknown")
            task_type = task.get("type", "Unknown")
            has_pbr = task.get("has_pbr", False)
            pbr_indicator = "[PBR]" if has_pbr else "[无PBR]"

            display_text = f"[{timestamp}] {task_type} {pbr_indicator} - {task_id}... ({status})"
            self.history_listbox.insert(tk.END, display_text)

    def download_selected_model(self):
        """下载选中的模型"""
        selected_indices = self.history_listbox.curselection()
        if not selected_indices:
            messagebox.showinfo("提示", "请先选中要下载的任务")
            return

        selected_index = selected_indices[0]
        task = self.task_history[selected_index]

        if task.get("status") != "success":
            messagebox.showwarning("警告", "只有成功完成的任务才能下载")
            return

        # 获取模型URL
        output = task.get("output", {})

        self.log_message("=== 尝试下载输出 ===")
        self.log_message(json.dumps(output, indent=2, ensure_ascii=False))
        self.log_message("=== 输出信息结束 ===")

        model_url = None
        file_extension = ".glb"
        model_type = "模型"

        # 优先查找model字段
        if "model" in output and output["model"]:
            model_url = output["model"]
            model_type = "GLB模型"
        elif "pbr_model" in output and output["pbr_model"]:
            model_url = output["pbr_model"]
            model_type = "PBR模型"
        elif "base_model" in output and output["base_model"]:
            model_url = output["base_model"]
            model_type = "基础模型"

        if not model_url:
            self.log_message("错误: 未找到可下载链接")
            messagebox.showwarning("警告", "未找到可下载链接")
            return

        # 从URL或响应中检测文件格式
        detected_format = self._detect_format_from_url(model_url, output)
        if detected_format:
            file_extension = detected_format
            self.log_message(f"检测到文件格式: {detected_format}")

        self.log_message(f"找到{model_type}: {model_url[:80]}...")

        # 根据格式设置文件类型
        if file_extension == ".fbx":
            filetypes = [("FBX 文件", "*.fbx"), ("所有文件", "*.*")]
        else:
            filetypes = [("GLB 文件", "*.glb"), ("所有文件", "*.*")]

        # 生成默认文件名和保存路径
        default_filename = "model"  # 默认文件名
        initial_dir = None  # 默认保存目录

        if self.current_workdir:
            workdir_name = os.path.basename(self.current_workdir.rstrip(os.sep))
            default_filename = workdir_name

            # 设置默认保存目录为05_Tex
            tex_folder = os.path.join(self.current_workdir, "05_Tex")
            if not os.path.exists(tex_folder):
                try:
                    os.makedirs(tex_folder)
                    self.log_message(f"创建05_Tex文件夹: {tex_folder}")
                except Exception as e:
                    self.log_message(f"创建05_Tex文件夹失败: {str(e)}")

            if os.path.exists(tex_folder):
                initial_dir = tex_folder

        # 添加扩展名
        default_filename += file_extension

        save_path = filedialog.asksaveasfilename(
            title=f"保存{model_type}",
            defaultextension=file_extension,
            initialfile=default_filename,
            initialdir=initial_dir,
            filetypes=filetypes
        )

        if not save_path:
            return

        self.log_message(f"开始下载模型到: {save_path}")

        # 在线程中下载
        threading.Thread(target=self._download_model_thread, args=(model_url, save_path), daemon=True).start()

    def _download_model_thread(self, model_url, save_path):
        """下载模型线程"""
        try:
            response = requests.get(model_url, timeout=60)

            if response.status_code == 200:
                with open(save_path, 'wb') as f:
                    f.write(response.content)

                self.log_message(f"模型下载完成: {save_path}")

                # 检查是否是GLB文件，如果是则询问是否转换为FBX
                if save_path.lower().endswith('.glb'):
                    self.root.after(0, lambda: self._ask_convert_to_fbx(save_path))
                else:
                    # 不是GLB，直接询问是否在C4D中打开
                    self.root.after(0, lambda: self._ask_open_in_c4d(save_path))
            else:
                raise Exception(f"下载失败: HTTP {response.status_code}")

        except Exception as e:
            self.log_message(f"错误: 下载失败 - {str(e)}")
            self.root.after(0, lambda: messagebox.showerror("错误", f"下载失败:\n{str(e)}"))

    def _ask_convert_to_fbx(self, glb_path):
        """询问是否将GLB转换为FBX"""
        result = messagebox.askyesno(
            "下载完成",
            f"GLB模型已保存到:\n{glb_path}\n\n是否转换为FBX格式?\n(将保留所有贴图)"
        )

        if result:
            # 在线程中执行转换
            threading.Thread(target=self._convert_glb_to_fbx_thread, args=(glb_path,), daemon=True).start()
        else:
            # 不转换，直接询问是否在C4D中打开GLB
            self._ask_open_in_c4d(glb_path)

    def _convert_glb_to_fbx_thread(self, glb_path):
        """在线程中将GLB转换为FBX"""
        try:
            self.log_message("开始转换GLB为FBX...")

            # 生成FBX文件路径（与GLB文件同目录）
            fbx_path = os.path.splitext(glb_path)[0] + ".fbx"

            # 查找Blender安装路径
            blender_exe = self._find_blender_executable()

            if not blender_exe:
                self.root.after(0, lambda: messagebox.showerror(
                    "错误",
                    "未找到Blender安装路径\n\n请先安装Blender或手动转换GLB文件\n(Blender是免费开源软件)"
                ))
                self.log_message("错误: 未找到Blender")
                # 仍然询问是否打开GLB文件
                self.root.after(0, lambda: self._ask_open_in_c4d(glb_path))
                return

            self.log_message(f"找到Blender: {blender_exe}")

            # 创建临时Python脚本用于Blender执行
            script_content = f'''
import bpy
import sys
import os

# 清除默认场景
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# 导入GLB文件
glb_path = r"{glb_path}"
print(f"正在导入GLB: {{glb_path}}")
bpy.ops.import_scene.gltf(filepath=glb_path)

# 导出为FBX
fbx_path = r"{fbx_path}"
print(f"正在导出FBX: {{fbx_path}}")
bpy.ops.export_scene.fbx(
    filepath=fbx_path,
    use_selection=False,
    global_scale=1.0,
    apply_scale_options='FBX_SCALE_ALL',
    axis_forward='-Z',
    axis_up='Y',
    path_mode='COPY',  # 复制纹理到FBX旁边
    embed_textures=True,  # 嵌入纹理
    bake_anim=False
)

print("转换完成!")
'''

            # 保存临时脚本
            script_path = os.path.join(os.path.dirname(glb_path), "temp_convert_script.py")
            with open(script_path, 'w', encoding='utf-8') as f:
                f.write(script_content)

            self.log_message(f"执行Blender转换...")

            # 执行Blender命令
            # 添加 --disable-autoexec 以禁用自动执行脚本，避免插件错误
            # 添加 --python-exit-code 以确保Python错误会反映在退出码中
            cmd = [
                blender_exe,
                "--background",  # 后台模式
                "--disable-autoexec",  # 禁用自动执行脚本
                "--python-exit-code", "1",  # Python错误时返回非零退出码
                "--python", script_path  # 执行Python脚本
            ]

            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )

            stdout, stderr = process.communicate(timeout=120)  # 2分钟超时

            # 删除临时脚本
            try:
                os.remove(script_path)
            except:
                pass

            # 安全检查 stdout 和 stderr
            if stdout is None:
                stdout = ""
            if stderr is None:
                stderr = ""

            if process.returncode == 0 and os.path.exists(fbx_path):
                self.log_message(f"✓ FBX转换成功: {fbx_path}")

                # 检查FBX文件大小
                fbx_size = os.path.getsize(fbx_path) / (1024 * 1024)  # MB
                self.log_message(f"FBX文件大小: {fbx_size:.2f} MB")

                # 询问是否在C4D中打开FBX
                self.root.after(0, lambda: messagebox.showinfo(
                    "转换成功",
                    f"FBX文件已保存:\n{fbx_path}\n\n文件大小: {fbx_size:.2f} MB"
                ))
                self.root.after(0, lambda: self._ask_open_in_c4d(fbx_path))
            else:
                raise Exception(f"Blender转换失败\n返回码: {process.returncode}\n\n{stderr[:500]}")

        except subprocess.TimeoutExpired:
            self.log_message("错误: Blender转换超时")
            self.root.after(0, lambda: messagebox.showerror("错误", "转换超时\n请检查GLB文件是否过大或损坏"))
            self.root.after(0, lambda: self._ask_open_in_c4d(glb_path))
        except Exception as e:
            self.log_message(f"错误: FBX转换失败 - {str(e)}")
            self.root.after(0, lambda: messagebox.showerror("错误", f"FBX转换失败:\n{str(e)}\n\n可以打开GLB文件或手动转换"))
            # 转换失败，询问是否打开GLB文件
            self.root.after(0, lambda: self._ask_open_in_c4d(glb_path))

    def _merge_objects_in_model(self, input_path):
        """使用Blender合并模型中的所有物体

        Args:
            input_path: 输入模型文件路径

        Returns:
            合并后的模型文件路径，失败返回None
        """
        try:
            self.log_message("开始合并模型中的所有物体...")

            # 查找Blender
            blender_exe = self._find_blender_executable()
            if not blender_exe:
                raise Exception("未找到Blender安装路径")

            self.log_message(f"使用Blender: {blender_exe}")

            # 生成输出文件路径（临时文件）
            file_dir = os.path.dirname(input_path)
            file_name = os.path.basename(input_path)
            name_without_ext, ext = os.path.splitext(file_name)
            output_path = os.path.join(file_dir, f"{name_without_ext}_merged{ext}")

            # 创建Blender Python脚本
            script_content = f'''
import bpy
import sys
import os

try:
    print("=== 开始Blender合并脚本 ===")

    # 清除默认场景
    print("清除默认场景...")
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

    input_file = r"{input_path}"
    output_file = r"{output_path}"

    print(f"输入文件: {{input_file}}")
    print(f"输出文件: {{output_file}}")

    # 检查输入文件是否存在
    if not os.path.exists(input_file):
        print(f"错误: 输入文件不存在: {{input_file}}")
        sys.exit(1)

    print(f"输入文件大小: {{os.path.getsize(input_file) / 1024:.2f}} KB")
    print(f"正在加载模型: {{input_file}}")

    # 根据文件类型导入
    if input_file.lower().endswith('.obj'):
        print("导入OBJ格式...")
        bpy.ops.import_scene.obj(filepath=input_file)
    elif input_file.lower().endswith('.fbx'):
        print("导入FBX格式...")
        bpy.ops.import_scene.fbx(filepath=input_file)
    elif input_file.lower().endswith('.glb'):
        print("导入GLB格式...")
        bpy.ops.import_scene.gltf(filepath=input_file)
    else:
        print(f"错误: 不支持的文件格式: {{input_file}}")
        sys.exit(1)

    print("导入完成，检查场景对象...")

    # 列出所有导入的对象
    all_objects = list(bpy.context.scene.objects)
    print(f"场景中总共有 {{len(all_objects)}} 个对象")
    for obj in all_objects:
        print(f"  - {{obj.name}} (类型: {{obj.type}})")

    # 选择所有mesh对象
    bpy.ops.object.select_all(action='DESELECT')
    mesh_objects = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']

    print(f"找到 {{len(mesh_objects)}} 个MESH对象")

    if len(mesh_objects) == 0:
        print("错误: 未找到任何MESH对象，无法合并")
        sys.exit(1)

    if len(mesh_objects) == 1:
        print("只有一个物体，无需合并，直接导出")
        # 选择该物体以便导出
        mesh_objects[0].select_set(True)
        bpy.context.view_layer.objects.active = mesh_objects[0]
    else:
        print(f"准备合并 {{len(mesh_objects)}} 个MESH对象:")
        for obj in mesh_objects:
            print(f"  - {{obj.name}}")

        # 选择所有mesh对象
        for obj in mesh_objects:
            obj.select_set(True)

        # 设置活动对象
        bpy.context.view_layer.objects.active = mesh_objects[0]

        print(f"开始合并...")

        # 合并对象（Join操作会保留UV）
        bpy.ops.object.join()

        print("合并完成!")

        # 获取合并后的对象
        merged_obj = bpy.context.view_layer.objects.active
        if merged_obj:
            print(f"合并后的对象: {{merged_obj.name}}")
        else:
            print("警告: 无法获取合并后的对象")

    # 导出合并后的模型
    print(f"开始导出到: {{output_file}}")

    try:
        if output_file.lower().endswith('.obj'):
            print("导出OBJ格式...")
            bpy.ops.export_scene.obj(
                filepath=output_file,
                use_selection=True,
                use_materials=True,
                use_uvs=True,
                keep_vertex_order=True,
                global_scale=1.0
            )
        elif output_file.lower().endswith('.fbx'):
            print("导出FBX格式...")
            bpy.ops.export_scene.fbx(
                filepath=output_file,
                use_selection=True,
                global_scale=1.0,
                apply_scale_options='FBX_SCALE_ALL',
                axis_forward='-Z',
                axis_up='Y',
                path_mode='COPY',
                embed_textures=True,
                bake_anim=False
            )
        elif output_file.lower().endswith('.glb'):
            print("导出GLB格式...")
            bpy.ops.export_scene.gltf(
                filepath=output_file,
                export_format='GLB',
                use_selection=True
            )
        else:
            print(f"警告: 未知的输出格式，尝试作为OBJ导出")
            bpy.ops.export_scene.obj(
                filepath=output_file,
                use_selection=True,
                use_materials=True,
                use_uvs=True,
                keep_vertex_order=True,
                global_scale=1.0
            )
    except Exception as export_error:
        print(f"导出时出错: {{str(export_error)}}")
        raise

    # 验证输出文件
    if os.path.exists(output_file):
        output_size = os.path.getsize(output_file) / 1024
        print(f"导出成功! 文件大小: {{output_size:.2f}} KB")
    else:
        print("错误: 导出文件未创建")
        sys.exit(1)

    print("=== 脚本执行完成 ===")
    print("SUCCESS")

except Exception as e:
    print(f"错误: {{str(e)}}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
'''

            # 保存临时脚本
            script_path = os.path.join(file_dir, "temp_merge_script.py")
            with open(script_path, 'w', encoding='utf-8') as f:
                f.write(script_content)

            self.log_message(f"执行Blender合并...")

            # 执行Blender命令
            # 添加 --disable-autoexec 以禁用自动执行脚本，避免插件错误
            # 添加 --python-exit-code 以确保Python错误会反映在退出码中
            cmd = [
                blender_exe,
                "--background",  # 后台模式
                "--disable-autoexec",  # 禁用自动执行脚本，避免插件加载错误
                "--python-exit-code", "1",  # Python错误时返回非零退出码
                "--python", script_path  # 执行Python脚本
            ]

            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )

            stdout, stderr = process.communicate(timeout=120)

            # 删除临时脚本
            try:
                os.remove(script_path)
            except:
                pass

            # 安全检查 stdout 和 stderr 是否为 None
            if stdout is None:
                stdout = ""
            if stderr is None:
                stderr = ""

            # 首先检查输出文件是否存在（这是最重要的成功标志）
            if os.path.exists(output_path):
                # 检查文件大小
                output_size = os.path.getsize(output_path)

                if output_size > 0:
                    # 文件存在且不为空，认为成功
                    self.log_message(f"✓ 物体合并成功: {output_path}")
                    self.log_message(f"合并后文件大小: {output_size / (1024 * 1024):.2f} MB")

                    # 如果有SUCCESS标记，说明完全成功
                    if stdout and "SUCCESS" in stdout:
                        self.log_message("✓ Blender脚本执行完全成功")
                    else:
                        # 文件存在但没有SUCCESS标记，可能有插件错误但不影响结果
                        self.log_message("注意: 文件已生成，但可能有非关键性警告")

                        # 检查是否是插件错误
                        if stderr and ("addon" in stderr.lower() or "plugin" in stderr.lower() or "lightning_boy_shader" in stderr):
                            self.log_message("检测到插件相关错误（不影响模型合并）")

                        # 显示错误信息供参考
                        if stderr:
                            self.log_message("Blender错误输出（仅供参考）:")
                            # 只显示前5行错误，避免插件错误刷屏
                            error_lines = stderr.split('\n')[:5]
                            for line in error_lines:
                                if line.strip():
                                    self.log_message(f"  {line}")

                    return output_path
                else:
                    # 文件存在但为空
                    self.log_message(f"错误: 输出文件为空: {output_path}")
                    try:
                        os.remove(output_path)
                        self.log_message("已删除空文件")
                    except:
                        pass

            # 文件不存在，这是真正的失败
            self.log_message("错误: 未能生成输出文件")

            if stdout:
                self.log_message("Blender标准输出:")
                for line in stdout.split('\n')[-20:]:  # 显示最后20行
                    if line.strip():
                        self.log_message(f"  {line}")
            else:
                self.log_message("  (无标准输出)")

            if stderr:
                self.log_message("Blender错误输出:")
                for line in stderr.split('\n')[-10:]:  # 显示最后10行错误
                    if line.strip():
                        self.log_message(f"  {line}")

            raise Exception(f"Blender合并失败\n返回码: {process.returncode}")

        except subprocess.TimeoutExpired:
            self.log_message("错误: Blender合并超时（超过120秒）")
            try:
                # 尝试终止进程
                if 'process' in locals():
                    process.kill()
                    self.log_message("已终止Blender进程")
            except:
                pass

            # 清理临时文件
            if 'script_path' in locals() and os.path.exists(script_path):
                try:
                    os.remove(script_path)
                    self.log_message("已清理临时脚本文件")
                except:
                    pass

            # 检查输出文件是否部分生成
            if 'output_path' in locals() and os.path.exists(output_path):
                try:
                    os.remove(output_path)
                    self.log_message("已清理部分生成的输出文件")
                except:
                    pass

            return None

        except Exception as e:
            self.log_message(f"错误: 合并物体失败 - {str(e)}")

            # 尝试输出更详细的错误信息
            import traceback
            self.log_message("详细错误信息:")
            for line in traceback.format_exc().split('\n'):
                if line.strip():
                    self.log_message(f"  {line}")

            # 清理临时文件
            if 'script_path' in locals() and os.path.exists(script_path):
                try:
                    os.remove(script_path)
                except:
                    pass

            return None

    def _find_blender_executable(self):
        """查找Blender可执行文件路径"""
        # 优先使用配置的路径
        if self.blender_path and os.path.exists(self.blender_path):
            self.log_message(f"使用配置的Blender路径: {self.blender_path}")
            return self.blender_path

        # 常见的Blender安装路径
        possible_paths = [
            r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe",
            r"C:\Program Files\Blender Foundation\Blender 4.1\blender.exe",
            r"C:\Program Files\Blender Foundation\Blender 4.0\blender.exe",
            r"C:\Program Files\Blender Foundation\Blender 3.6\blender.exe",
            r"C:\Program Files\Blender Foundation\Blender 3.5\blender.exe",
            r"C:\Program Files\Blender Foundation\Blender 3.4\blender.exe",
            r"C:\Program Files\Blender Foundation\Blender 3.3\blender.exe",
            r"C:\Program Files\Blender Foundation\Blender 3.2\blender.exe",
            r"C:\Program Files\Blender Foundation\Blender 3.1\blender.exe",
            r"C:\Program Files\Blender Foundation\Blender\blender.exe",
        ]

        # 检查可能的路径
        for path in possible_paths:
            if os.path.exists(path):
                self.log_message(f"自动找到Blender: {path}")
                return path

        # 尝试从环境变量中查找
        try:
            result = subprocess.run(
                ["where", "blender"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0 and result.stdout.strip():
                found_path = result.stdout.strip().split('\n')[0]
                self.log_message(f"从环境变量找到Blender: {found_path}")
                return found_path
        except:
            pass

        return None

    def _ask_open_in_c4d(self, file_path):
        """询问是否在C4D中打开模型"""
        result = messagebox.askyesno(
            "打开模型",
            f"模型已保存到:\n{file_path}\n\n是否在Cinema 4D中打开?"
        )

        if result:
            self._open_in_c4d(file_path)

    def _open_in_c4d(self, file_path):
        """在Cinema 4D中打开模型"""
        try:
            # 常见的C4D安装路径
            c4d_paths = [
                r"C:\Program Files\Maxon Cinema 4D 2024\Cinema 4D.exe",
                r"C:\Program Files\Maxon Cinema 4D 2023\Cinema 4D.exe",
                r"C:\Program Files\Maxon Cinema 4D R26\Cinema 4D.exe",
                r"C:\Program Files\Maxon Cinema 4D R25\Cinema 4D.exe",
                r"C:\Program Files\Maxon Cinema 4D S26\Cinema 4D.exe",
                r"C:\Program Files\MAXON\Cinema 4D 2024\Cinema 4D.exe",
                r"C:\Program Files\MAXON\Cinema 4D 2023\Cinema 4D.exe",
                r"C:\Program Files\MAXON\Cinema 4D R26\Cinema 4D.exe",
                r"C:\Program Files\MAXON\Cinema 4D R25\Cinema 4D.exe",
            ]

            # 查找已安装的C4D
            c4d_exe = None
            for path in c4d_paths:
                if os.path.exists(path):
                    c4d_exe = path
                    break

            if c4d_exe:
                self.log_message(f"在C4D中打开: {file_path}")
                self.log_message(f"C4D路径: {c4d_exe}")

                # 使用subprocess打开C4D并加载文件
                subprocess.Popen([c4d_exe, file_path])

                self.log_message("已启动Cinema 4D")
            else:
                # 如果找不到C4D，尝试使用系统默认程序打开
                self.log_message("未找到Cinema 4D安装路径，尝试使用默认程序打开...")
                os.startfile(file_path)
                messagebox.showinfo("提示", "未找到Cinema 4D，已使用默认程序打开文件")

        except Exception as e:
            self.log_message(f"错误: 打开文件失败 - {str(e)}")
            messagebox.showerror("错误", f"打开文件失败:\n{str(e)}")

    def add_pbr_to_task(self):
        """给选中的任务添加PBR"""
        selected_indices = self.history_listbox.curselection()
        if not selected_indices:
            messagebox.showinfo("提示", "请先选中要添加PBR的任务")
            return

        selected_index = selected_indices[0]
        task = self.task_history[selected_index]

        if task.get("status") != "success":
            messagebox.showwarning("警告", "只有成功完成的任务才能添加PBR")
            return

        # 检查是否已有PBR
        if task.get("has_pbr", False):
            result = messagebox.askyesno("提示", "该任务已包含PBR,是否重新生成?")
            if not result:
                return

        # 获取original_model_task_id
        original_task_id = task.get("task_id")
        if task.get("type") == "texture_model":
            # 如果是纹理任务,使用其original_model_task_id
            original_task_id = task.get("original_model_task_id", original_task_id)

        self.log_message(f"开始为任务添加PBR: {original_task_id}")

        # 在线程中执行
        threading.Thread(target=self._add_pbr_thread, args=(original_task_id,), daemon=True).start()

    def _add_pbr_thread(self, original_task_id):
        """添加PBR线程"""
        try:
            url = f"{self.api_base_url}/task"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            # 构建请求数据（添加PBR但不重新生成纹理）
            data = {
                "type": "texture_model",
                "original_model_task_id": original_task_id,
                "texture": False,  # 不重新生成纹理
                "pbr": True,  # 只生成PBR
                "model_version": self.model_version_var.get()
            }

            self.log_message("=== 添加PBR API请求数据 ===")
            self.log_message(json.dumps(data, indent=2, ensure_ascii=False))
            self.log_message("=== 请求数据结束 ===")

            # 发送请求
            response = requests.post(url, headers=headers, json=data, timeout=30)
            response_data = response.json()

            if response.status_code == 200 and response_data.get("code") == 0:
                task_id = response_data["data"]["task_id"]
                self.current_task_id = task_id

                self.root.after(0, lambda: self.task_id_label.config(text=task_id, foreground="blue"))
                self.log_message(f"PBR生成任务创建成功, ID: {task_id}")

                # 启动进度条
                self.root.after(0, lambda: self.progress_bar.start(10))
                self.root.after(0, lambda: self.task_status_label.config(text="生成PBR中...", foreground="blue"))

                # 开始轮询任务状态
                self._poll_task_status()
            else:
                error_msg = response_data.get("message", "未知错误")
                raise Exception(f"添加PBR失败: {error_msg}")

        except Exception as e:
            self.log_message(f"错误: 添加PBR失败 - {str(e)}")
            self.root.after(0, lambda: messagebox.showerror("错误", f"添加PBR失败:\n{str(e)}"))

    def extract_textures(self):
        """从GLB文件中提取纹理"""
        selected_indices = self.history_listbox.curselection()
        if not selected_indices:
            messagebox.showinfo("提示", "请先选中要提取纹理的任务")
            return

        selected_index = selected_indices[0]
        task = self.task_history[selected_index]

        if task.get("status") != "success":
            messagebox.showwarning("警告", "只有成功完成的任务才能提取纹理")
            return

        # 获取模型URL
        output = task.get("output", {})
        model_url = output.get("model") or output.get("pbr_model") or output.get("base_model")

        if not model_url:
            messagebox.showwarning("警告", "未找到可下载链接")
            return

        # 选择保存目录
        output_folder = filedialog.askdirectory(title="选择纹理保存目录")
        if not output_folder:
            return

        self.log_message(f"开始提取纹理到: {output_folder}")

        # 在线程中执行
        threading.Thread(target=self._extract_textures_thread,
                        args=(model_url, output_folder),
                        daemon=True).start()

    def _extract_textures_thread(self, model_url, output_folder):
        """提取纹理线程"""
        try:
            # 下载模型文件
            self.log_message("正在下载模型文件...")
            response = requests.get(model_url, timeout=60)

            if response.status_code != 200:
                raise Exception(f"下载失败: HTTP {response.status_code}")

            file_data = response.content
            self.log_message(f"文件下载完成, 大小: {len(file_data)} bytes")

            # 检测文件格式
            file_format = self._detect_file_format(file_data)
            self.log_message(f"检测到文件格式: {file_format or '未知'}")

            textures = []
            if file_format == 'glb':
                # 解析GLB文件
                self.log_message("开始解析GLB文件...")
                textures = self._parse_glb_textures(file_data)
            elif file_format == 'fbx':
                # 解析FBX文件
                self.log_message("开始解析FBX文件...")
                textures = self._parse_fbx_textures(file_data)
            else:
                self.log_message("无法识别文件格式，尝试作为GLB解析...")
                textures = self._parse_glb_textures(file_data)

            if not textures:
                self.log_message("未在文件中找到嵌入的纹理")
                self.root.after(0, lambda: messagebox.showinfo("提示",
                    "未在文件中找到嵌入的纹理\n" +
                    "可能纹理是外部引用的"))
                return

            # 保存纹理
            for i, (texture_name, texture_data, texture_format) in enumerate(textures):
                ext = texture_format.lower()
                if not ext.startswith('.'):
                    ext = '.' + ext

                if not texture_name:
                    texture_name = f"texture_{i}"

                # 确保文件名有扩展名
                if not texture_name.endswith(ext):
                    texture_name += ext

                output_path = os.path.join(output_folder, texture_name)

                with open(output_path, 'wb') as f:
                    f.write(texture_data)

                self.log_message(f"已保存纹理: {texture_name} ({len(texture_data)} bytes)")

            self.log_message(f"纹理提取完成! 共提取 {len(textures)} 个纹理")
            self.root.after(0, lambda: messagebox.showinfo("成功",
                f"纹理提取完成!\n共提取 {len(textures)} 个纹理\n保存位置: {output_folder}"))

        except Exception as e:
            self.log_message(f"错误: 纹理提取失败 - {str(e)}")
            import traceback
            self.log_message(traceback.format_exc())
            self.root.after(0, lambda: messagebox.showerror("错误", f"纹理提取失败:\n{str(e)}"))

    def _detect_format_from_url(self, url, output):
        """从URL或output中检测文件格式"""
        # 检查URL中的文件扩展名
        if '.fbx' in url.lower():
            return '.fbx'
        elif '.glb' in url.lower():
            return '.glb'
        elif '.gltf' in url.lower():
            return '.gltf'

        # 检查output中的format字段
        if 'format' in output:
            format_str = output['format'].lower()
            if 'fbx' in format_str:
                return '.fbx'
            elif 'glb' in format_str:
                return '.glb'
            elif 'gltf' in format_str:
                return '.gltf'

        # 默认返回None，使用默认格式
        return None

    def _detect_file_format(self, file_data):
        """通过文件头检测文件格式"""
        if len(file_data) < 4:
            return None

        # 检查GLB文件头 (glTF)
        if file_data[:4] == b'glTF' or struct.unpack('<I', file_data[:4])[0] == 0x46546C67:
            return 'glb'

        # 检查FBX文件头
        if file_data[:20].startswith(b'Kaydara FBX Binary'):
            return 'fbx'

        # 检查FBX ASCII格式
        try:
            header = file_data[:100].decode('utf-8', errors='ignore')
            if 'FBX' in header and 'Creator' in header:
                return 'fbx'
        except:
            pass

        return None

    def _parse_fbx_textures(self, fbx_data):
        """解析FBX文件中的纹理"""
        try:
            textures = []

            # 检查FBX文件头
            if not fbx_data[:20].startswith(b'Kaydara FBX Binary'):
                self.log_message("不是FBX二进制文件，尝试解析为ASCII FBX")
                return self._parse_fbx_ascii_textures(fbx_data)

            self.log_message("开始解析FBX二进制文件...")
            self.log_message(f"文件大小: {len(fbx_data)} bytes")

            # 读取版本号
            offset = 27
            version = struct.unpack('<I', fbx_data[offset:offset+4])[0]
            offset += 4
            self.log_message(f"FBX版本: {version}")

            # 解析节点树，收集所有节点信息
            all_nodes = {}  # {node_name: count}
            texture_data_list = []

            self.log_message("开始遍历FBX节点树...")
            self._parse_fbx_node_improved(fbx_data, offset, version, all_nodes, texture_data_list)

            # 显示所有找到的节点类型
            self.log_message(f"=== 找到的所有节点类型 ===")
            for node_name, count in sorted(all_nodes.items()):
                self.log_message(f"  {node_name}: {count} 个")
            self.log_message(f"=== 节点类型列表结束 ===")

            self.log_message(f"找到 {len(texture_data_list)} 个可能的纹理数据")

            # 提取纹理
            for i, (node_name, content_data) in enumerate(texture_data_list):
                if content_data and len(content_data) > 100:  # 至少100字节才可能是有效图像
                    # 检测图像格式
                    texture_format = self._detect_image_format(content_data)

                    if texture_format:
                        texture_name = node_name or f"texture_{i}"
                        textures.append((texture_name, content_data, texture_format))
                        self.log_message(f"✓ 提取纹理: {texture_name} ({texture_format}, {len(content_data)} bytes)")
                    else:
                        self.log_message(f"✗ 无法识别图像格式 (数据大小: {len(content_data)} bytes, 前16字节: {content_data[:16].hex()})")

            return textures

        except Exception as e:
            self.log_message(f"解析FBX文件失败: {str(e)}")
            import traceback
            self.log_message(traceback.format_exc())
            return []

    def _parse_fbx_node_improved(self, data, offset, version, all_nodes, texture_data_list, depth=0):
        """改进的FBX节点递归解析"""
        try:
            max_depth = 100  # 防止无限递归
            if depth > max_depth:
                self.log_message(f"警告: 达到最大递归深度 {max_depth}")
                return offset

            nodes_at_this_level = 0

            while offset < len(data) - 13:
                nodes_at_this_level += 1

                # 读取节点头
                header_size = 25 if version >= 7500 else 13
                if offset + header_size > len(data):
                    break

                # 对于版本 >= 7500，使用64位偏移
                if version >= 7500:
                    end_offset = struct.unpack('<Q', data[offset:offset+8])[0]
                    num_properties = struct.unpack('<Q', data[offset+8:offset+16])[0]
                    property_list_len = struct.unpack('<Q', data[offset+16:offset+24])[0]
                    name_len = struct.unpack('<B', data[offset+24:offset+25])[0]
                else:
                    end_offset = struct.unpack('<I', data[offset:offset+4])[0]
                    num_properties = struct.unpack('<I', data[offset+4:offset+8])[0]
                    property_list_len = struct.unpack('<I', data[offset+8:offset+12])[0]
                    name_len = struct.unpack('<B', data[offset+12:offset+13])[0]

                # 检查结束标记
                if end_offset == 0:
                    return offset + header_size

                # 读取节点名称
                name_start = offset + header_size
                if name_start + name_len > len(data):
                    break

                node_name = data[name_start:name_start+name_len].decode('utf-8', errors='ignore')

                # 统计节点类型
                if node_name:
                    all_nodes[node_name] = all_nodes.get(node_name, 0) + 1

                # 读取属性
                prop_start = name_start + name_len
                prop_end = prop_start + property_list_len

                if prop_end > len(data) or end_offset > len(data):
                    self.log_message(f"警告: 节点 '{node_name}' 的偏移量超出文件范围")
                    break

                # 查找包含纹理数据的节点
                # Video节点 - FBX标准的纹理存储节点
                # Texture节点 - 纹理定义
                # Content节点 - 可能包含嵌入数据
                if node_name in ["Video", "Texture", "Content", "RelativeFilename", "Filename"]:
                    if depth <= 5:  # 只在前几层记录详细信息
                        self.log_message(f"{'  ' * depth}→ 找到 {node_name} 节点 (属性数: {num_properties}, 属性长度: {property_list_len})")

                    # 解析属性
                    prop_offset = prop_start
                    item_name = ""
                    content_data = None

                    for prop_idx in range(int(num_properties)):
                        if prop_offset >= prop_end:
                            break

                        prop_type = chr(data[prop_offset])
                        prop_offset += 1

                        # 解析属性值
                        if prop_type == 'S':  # String
                            if prop_offset + 4 <= len(data):
                                str_len = struct.unpack('<I', data[prop_offset:prop_offset+4])[0]
                                prop_offset += 4
                                if prop_offset + str_len <= len(data) and str_len < 10000:  # 防止异常长度
                                    prop_value = data[prop_offset:prop_offset+str_len].decode('utf-8', errors='ignore')
                                    # 提取文件名
                                    if prop_idx <= 2:  # 前几个属性可能是名称
                                        if '.' in prop_value:  # 看起来像文件名
                                            item_name = prop_value.split('\\')[-1].split('/')[-1]
                                    prop_offset += str_len
                        elif prop_type == 'R':  # Raw binary - 可能是纹理数据
                            if prop_offset + 4 <= len(data):
                                raw_len = struct.unpack('<I', data[prop_offset:prop_offset+4])[0]
                                prop_offset += 4
                                if raw_len > 100 and raw_len < 50 * 1024 * 1024:  # 100字节到50MB之间
                                    if prop_offset + raw_len <= len(data):
                                        content_data = data[prop_offset:prop_offset+raw_len]
                                        self.log_message(f"{'  ' * depth}  找到二进制数据: {len(content_data)} bytes")
                                    prop_offset += raw_len
                                else:
                                    prop_offset += raw_len
                        elif prop_type in 'YCI':  # 2, 1, 4 bytes
                            sizes = {'Y': 2, 'C': 1, 'I': 4}
                            prop_offset += sizes.get(prop_type, 1)
                        elif prop_type in 'FD':  # 4, 8 bytes
                            sizes = {'F': 4, 'D': 8}
                            prop_offset += sizes.get(prop_type, 4)
                        elif prop_type == 'L':  # 8 bytes
                            prop_offset += 8
                        else:
                            # 未知类型，尝试跳过
                            if depth <= 2:
                                self.log_message(f"{'  ' * depth}  未知属性类型: {prop_type}")
                            break

                    if content_data:
                        texture_data_list.append((item_name or node_name, content_data))

                # 递归解析嵌套节点
                if prop_end < end_offset:
                    self._parse_fbx_node_improved(data, prop_end, version, all_nodes, texture_data_list, depth + 1)

                offset = end_offset

                # 防止无限循环
                if nodes_at_this_level > 10000:
                    self.log_message(f"警告: 在深度 {depth} 处理了过多节点，停止解析")
                    break

            return offset

        except Exception as e:
            self.log_message(f"解析FBX节点出错 (深度 {depth}): {str(e)}")
            import traceback
            self.log_message(traceback.format_exc())
            return offset

    def _parse_fbx_node(self, data, offset, version, video_nodes, depth=0):
        """递归解析FBX节点"""
        try:
            max_depth = 50  # 防止无限递归
            if depth > max_depth:
                return offset

            while offset < len(data) - 13:
                # 读取节点头
                if offset + 25 > len(data):
                    break

                # 对于版本 >= 7500，使用64位偏移
                if version >= 7500:
                    end_offset = struct.unpack('<Q', data[offset:offset+8])[0]
                    num_properties = struct.unpack('<Q', data[offset+8:offset+16])[0]
                    property_list_len = struct.unpack('<Q', data[offset+16:offset+24])[0]
                    name_len = struct.unpack('<B', data[offset+24:offset+25])[0]
                    header_size = 25
                else:
                    end_offset = struct.unpack('<I', data[offset:offset+4])[0]
                    num_properties = struct.unpack('<I', data[offset+4:offset+8])[0]
                    property_list_len = struct.unpack('<I', data[offset+8:offset+12])[0]
                    name_len = struct.unpack('<B', data[offset+12:offset+13])[0]
                    header_size = 13

                # 检查结束标记
                if end_offset == 0:
                    return offset + header_size

                # 读取节点名称
                name_start = offset + header_size
                if name_start + name_len > len(data):
                    break

                node_name = data[name_start:name_start+name_len].decode('utf-8', errors='ignore')

                # 读取属性
                prop_start = name_start + name_len
                prop_end = prop_start + property_list_len

                if prop_end > len(data):
                    break

                # 如果是Video节点，提取Content属性
                if node_name == "Video":
                    self.log_message(f"{'  ' * depth}找到Video节点")

                    # 解析属性
                    prop_offset = prop_start
                    video_name = ""
                    content_data = None

                    for prop_idx in range(int(num_properties)):
                        if prop_offset >= prop_end:
                            break

                        prop_type = chr(data[prop_offset])
                        prop_offset += 1

                        # 解析属性值
                        if prop_type == 'S':  # String
                            if prop_offset + 4 <= len(data):
                                str_len = struct.unpack('<I', data[prop_offset:prop_offset+4])[0]
                                prop_offset += 4
                                if prop_offset + str_len <= len(data):
                                    prop_value = data[prop_offset:prop_offset+str_len].decode('utf-8', errors='ignore')
                                    if prop_idx == 1:  # 第二个属性通常是名称
                                        video_name = prop_value.split('\\')[-1].split('/')[-1]  # 提取文件名
                                    prop_offset += str_len
                        elif prop_type == 'R':  # Raw binary
                            if prop_offset + 4 <= len(data):
                                raw_len = struct.unpack('<I', data[prop_offset:prop_offset+4])[0]
                                prop_offset += 4
                                if prop_offset + raw_len <= len(data):
                                    content_data = data[prop_offset:prop_offset+raw_len]
                                    prop_offset += raw_len
                        elif prop_type in 'YCI':  # 2, 1, 4 bytes
                            sizes = {'Y': 2, 'C': 1, 'I': 4}
                            prop_offset += sizes[prop_type]
                        elif prop_type in 'FD':  # 4, 8 bytes
                            sizes = {'F': 4, 'D': 8}
                            prop_offset += sizes[prop_type]
                        elif prop_type == 'L':  # 8 bytes
                            prop_offset += 8
                        else:
                            # 未知类型，跳过
                            break

                    if content_data:
                        video_nodes.append((video_name, content_data))

                # 递归解析嵌套节点
                if prop_end < end_offset:
                    self._parse_fbx_node(data, prop_end, version, video_nodes, depth + 1)

                offset = end_offset

            return offset

        except Exception as e:
            self.log_message(f"解析FBX节点出错: {str(e)}")
            return offset

    def _parse_fbx_ascii_textures(self, fbx_data):
        """解析FBX ASCII格式中的纹理（暂不支持）"""
        self.log_message("FBX ASCII格式暂不支持纹理提取")
        return []

    def _detect_image_format(self, data):
        """检测图像格式"""
        if len(data) < 12:
            return None

        # PNG
        if data[:8] == b'\x89PNG\r\n\x1a\n':
            return '.png'

        # JPEG
        if data[:2] == b'\xff\xd8' and data[-2:] == b'\xff\xd9':
            return '.jpg'

        # JPEG (另一种检测方式)
        if data[:3] == b'\xff\xd8\xff':
            return '.jpg'

        # BMP
        if data[:2] == b'BM':
            return '.bmp'

        # TGA
        if len(data) >= 18:
            # TGA没有固定的magic number，通过特征判断
            image_type = data[2]
            if image_type in [1, 2, 3, 9, 10, 11]:
                return '.tga'

        # DDS
        if data[:4] == b'DDS ':
            return '.dds'

        return None

    def _parse_glb_textures(self, glb_data):
        """解析GLB文件中的纹理"""
        try:
            textures = []

            # GLB文件格式：
            # Header (12 bytes): magic, version, length
            # JSON chunk: chunkLength (4), chunkType (4), chunkData
            # BIN chunk: chunkLength (4), chunkType (4), chunkData

            offset = 0

            # 读取头部 (使用小端字节序)
            magic = struct.unpack('<I', glb_data[offset:offset+4])[0]
            offset += 4
            if magic != 0x46546C67:  # "glTF"
                raise Exception("不是有效的GLB文件")

            version = struct.unpack('<I', glb_data[offset:offset+4])[0]
            offset += 4
            length = struct.unpack('<I', glb_data[offset:offset+4])[0]
            offset += 4

            self.log_message(f"GLB版本: {version}, 总大小: {length}")

            # 读取JSON chunk
            json_chunk_length = struct.unpack('<I', glb_data[offset:offset+4])[0]
            offset += 4
            json_chunk_type = struct.unpack('<I', glb_data[offset:offset+4])[0]
            offset += 4

            if json_chunk_type != 0x4E4F534A:  # "JSON"
                raise Exception("JSON chunk类型错误")

            json_data = glb_data[offset:offset+json_chunk_length].decode('utf-8')
            offset += json_chunk_length

            gltf = json.loads(json_data)
            self.log_message(f"解析GLTF JSON成功")

            # 读取BIN chunk（如果存在）
            bin_data = None
            if offset < len(glb_data):
                bin_chunk_length = struct.unpack('<I', glb_data[offset:offset+4])[0]
                offset += 4
                bin_chunk_type = struct.unpack('<I', glb_data[offset:offset+4])[0]
                offset += 4

                if bin_chunk_type == 0x004E4942:  # "BIN\0"
                    bin_data = glb_data[offset:offset+bin_chunk_length]
                    self.log_message(f"找到BIN chunk, 大小: {len(bin_data)}")

            # 提取纹理
            if 'images' in gltf:
                self.log_message(f"找到 {len(gltf['images'])} 个图像")

                for img_idx, image in enumerate(gltf['images']):
                    texture_name = image.get('name', f'texture_{img_idx}')

                    # 检查是否是嵌入的纹理
                    if 'bufferView' in image:
                        buffer_view_idx = image['bufferView']
                        buffer_view = gltf['bufferViews'][buffer_view_idx]
                        buffer_idx = buffer_view.get('buffer', 0)
                        byte_offset = buffer_view.get('byteOffset', 0)
                        byte_length = buffer_view['byteLength']

                        if bin_data and buffer_idx == 0:
                            texture_data = bin_data[byte_offset:byte_offset+byte_length]

                            # 确定格式
                            mime_type = image.get('mimeType', 'image/png')
                            if mime_type == 'image/jpeg':
                                texture_format = '.jpg'
                            elif mime_type == 'image/png':
                                texture_format = '.png'
                            else:
                                texture_format = '.bin'

                            textures.append((texture_name, texture_data, texture_format))
                            self.log_message(f"提取纹理: {texture_name} ({mime_type}, {len(texture_data)} bytes)")

                    # 检查是否是data URI
                    elif 'uri' in image:
                        uri = image['uri']
                        if uri.startswith('data:'):
                            # 解析data URI
                            header, encoded = uri.split(',', 1)
                            texture_data = base64.b64decode(encoded)

                            if 'image/jpeg' in header:
                                texture_format = '.jpg'
                            elif 'image/png' in header:
                                texture_format = '.png'
                            else:
                                texture_format = '.bin'

                            textures.append((texture_name, texture_data, texture_format))
                            self.log_message(f"从data URI提取纹理: {texture_name} ({texture_format}, {len(texture_data)} bytes)")

            return textures

        except Exception as e:
            self.log_message(f"解析GLB文件失败: {str(e)}")
            raise

    def organize_textures(self):
        """整理05_Tex文件夹中的贴图文件名"""
        if not self.current_workdir:
            messagebox.showwarning("警告", "请先设置工作目录")
            return

        tex_folder = os.path.join(self.current_workdir, "05_Tex")
        if not os.path.exists(tex_folder):
            messagebox.showwarning("警告", f"05_Tex文件夹不存在:\n{tex_folder}")
            return

        # 获取文件夹中的所有图片文件
        image_extensions = ('.png', '.jpg', '.jpeg', '.tif', '.tiff', '.tga', '.exr', '.bmp')
        image_files = []

        try:
            for filename in os.listdir(tex_folder):
                if filename.lower().endswith(image_extensions):
                    full_path = os.path.join(tex_folder, filename)
                    image_files.append(full_path)
        except Exception as e:
            messagebox.showerror("错误", f"读取文件夹失败:\n{str(e)}")
            return

        if not image_files:
            messagebox.showinfo("提示", f"05_Tex文件夹中没有找到图片文件")
            return

        self.log_message(f"在05_Tex中找到 {len(image_files)} 个图片文件")

        # 显示整理对话框
        self._show_organize_dialog(tex_folder, image_files)

    def _show_organize_dialog(self, tex_folder, image_files):
        """显示贴图整理对话框"""
        dialog = tk.Toplevel(self.root)
        dialog.title("整理贴图文件")
        dialog.geometry("1000x700")
        dialog.transient(self.root)
        dialog.grab_set()

        # 获取工作目录名作为前缀
        workdir_name = os.path.basename(self.current_workdir.rstrip(os.sep))

        # 说明
        ttk.Label(
            dialog,
            text=f"请点击选择贴图，然后分配类型（可跳过）\n文件将重命名为：{workdir_name}_N, {workdir_name}_A, {workdir_name}_M, {workdir_name}_S, {workdir_name}_AO",
            padding=10,
            font=("Arial", 9)
        ).pack(fill=tk.X)

        # 创建主框架
        main_frame = ttk.Frame(dialog)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # 左侧：图片预览
        left_frame = ttk.LabelFrame(main_frame, text="可用图片（点击选择）", padding=10)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

        # 创建Canvas和滚动条用于图片预览
        canvas_container = ttk.Frame(left_frame)
        canvas_container.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(canvas_container, bg="gray95", highlightthickness=1)
        v_scrollbar = ttk.Scrollbar(canvas_container, orient=tk.VERTICAL, command=canvas.yview)
        canvas.configure(yscrollcommand=v_scrollbar.set)

        v_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # 创建Frame用于放置图像
        images_frame = ttk.Frame(canvas)
        canvas_window = canvas.create_window((0, 0), window=images_frame, anchor=tk.NW)

        # 绑定Canvas大小变化
        def on_frame_configure(event):
            canvas.configure(scrollregion=canvas.bbox("all"))

        images_frame.bind("<Configure>", on_frame_configure)

        # 存储PhotoImage引用，防止垃圾回收
        photo_refs = []
        selected_image_index = [None]  # 使用列表存储，方便在闭包中修改

        # 加载并显示图片
        for idx, img_path in enumerate(image_files):
            try:
                # 创建图片卡片Frame
                card_frame = ttk.Frame(images_frame, relief=tk.RAISED, borderwidth=2)
                card_frame.pack(fill=tk.X, padx=5, pady=5)

                # 内容容器（横向布局）
                content_frame = ttk.Frame(card_frame)
                content_frame.pack(fill=tk.X, padx=5, pady=5)

                # 左侧：缩略图
                try:
                    img = Image.open(img_path)
                    img.thumbnail((120, 120), Image.Resampling.LANCZOS)
                    photo = ImageTk.PhotoImage(img)
                    photo_refs.append(photo)

                    img_label = tk.Label(content_frame, image=photo, cursor="hand2", bg="white", relief=tk.SUNKEN)
                    img_label.image = photo  # 保持对PhotoImage的强引用，防止被垃圾回收
                    img_label.pack(side=tk.LEFT, padx=5)
                except Exception as e:
                    # 如果图片加载失败，显示占位符
                    placeholder = tk.Label(content_frame, text="[图片]", width=15, height=8,
                                         relief=tk.SUNKEN, bg="gray80")
                    placeholder.pack(side=tk.LEFT, padx=5)
                    img_label = placeholder

                # 右侧：文件信息
                info_frame = ttk.Frame(content_frame)
                info_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10)

                # 文件名
                filename = os.path.basename(img_path)
                name_label = ttk.Label(info_frame, text=filename, font=("Arial", 10, "bold"), wraplength=400)
                name_label.pack(anchor=tk.W, pady=2)

                # 文件大小和尺寸
                try:
                    file_size = os.path.getsize(img_path) / 1024  # KB
                    img_temp = Image.open(img_path)
                    dimensions = f"{img_temp.width}×{img_temp.height}px"
                    info_text = f"大小: {file_size:.1f} KB | 尺寸: {dimensions}"
                except:
                    info_text = f"大小: {os.path.getsize(img_path) / 1024:.1f} KB"

                info_label = ttk.Label(info_frame, text=info_text, foreground="gray", font=("Arial", 8))
                info_label.pack(anchor=tk.W, pady=2)

                # 选中状态指示
                status_label = ttk.Label(info_frame, text="", foreground="green", font=("Arial", 9, "bold"))
                status_label.pack(anchor=tk.W, pady=2)

                # 绑定点击事件
                def make_select_handler(index, card, status_lbl):
                    def handler(event=None):
                        # 取消之前的选中状态
                        if selected_image_index[0] is not None:
                            # 重置之前选中的卡片
                            for widget in images_frame.winfo_children():
                                widget.config(relief=tk.RAISED, borderwidth=2)
                            # 清除状态标签
                            for widget in images_frame.winfo_children():
                                for child in widget.winfo_children():
                                    if isinstance(child, ttk.Frame):
                                        for subchild in child.winfo_children():
                                            if isinstance(subchild, ttk.Frame):
                                                for label in subchild.winfo_children():
                                                    if isinstance(label, ttk.Label) and label.cget("foreground") == "green":
                                                        label.config(text="")

                        # 设置当前选中
                        selected_image_index[0] = index
                        card.config(relief=tk.SOLID, borderwidth=3)
                        status_lbl.config(text="✓ 已选中")
                        self.log_message(f"选中图片: {os.path.basename(image_files[index])}")

                    return handler

                select_handler = make_select_handler(idx, card_frame, status_label)
                card_frame.bind("<Button-1>", select_handler)
                img_label.bind("<Button-1>", select_handler)
                name_label.bind("<Button-1>", select_handler)
                info_label.bind("<Button-1>", select_handler)

            except Exception as e:
                self.log_message(f"加载图片失败 {os.path.basename(img_path)}: {str(e)}")

        # 右侧：贴图类型选择
        right_frame = ttk.LabelFrame(main_frame, text="贴图分配", padding=10)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 0))

        # 贴图类型映射
        texture_types = [
            ("Normal (法线)", "_N", "normal_file"),
            ("Albedo/Color (颜色)", "_A", "albedo_file"),
            ("Metallic (金属度)", "_M", "metallic_file"),
            ("Roughness (粗糙度)", "_R", "roughness_file"),
            ("Specular (高光)", "_S", "specular_file"),
            ("AO (环境光遮蔽)", "_AO", "ao_file"),
            ("Emission (自发光)", "_E", "emission_file"),
        ]

        # 存储选择结果
        texture_selections = {}

        def create_texture_row(parent, label_text, suffix, key):
            """创建一行贴图选择控件"""
            row_frame = ttk.Frame(parent)
            row_frame.pack(fill=tk.X, pady=5)

            # 标签
            ttk.Label(row_frame, text=label_text, width=20).pack(side=tk.LEFT)

            # 文件名显示
            file_label = ttk.Label(row_frame, text="未选择", foreground="gray", width=30, anchor=tk.W)
            file_label.pack(side=tk.LEFT, padx=5)

            # 按钮框架
            btn_frame = ttk.Frame(row_frame)
            btn_frame.pack(side=tk.LEFT)

            def select_current():
                """选择当前选中的文件"""
                if selected_image_index[0] is None:
                    messagebox.showwarning("警告", "请先点击选择一张图片")
                    return

                selected_index = selected_image_index[0]
                selected_file = image_files[selected_index]
                texture_selections[key] = selected_file
                file_label.config(text=os.path.basename(selected_file), foreground="green")
                self.log_message(f"已分配 {label_text}: {os.path.basename(selected_file)}")

            def clear_selection():
                """清除选择"""
                if key in texture_selections:
                    del texture_selections[key]
                file_label.config(text="未选择", foreground="gray")
                self.log_message(f"已清除 {label_text} 的选择")

            ttk.Button(btn_frame, text="选择当前", command=select_current, width=10).pack(side=tk.LEFT, padx=2)
            ttk.Button(btn_frame, text="清除", command=clear_selection, width=8).pack(side=tk.LEFT, padx=2)

        # 创建所有贴图类型的选择行
        for label, suffix, key in texture_types:
            create_texture_row(right_frame, label, suffix, key)

        # 底部按钮
        bottom_frame = ttk.Frame(dialog)
        bottom_frame.pack(fill=tk.X, padx=10, pady=10)

        def confirm_organize():
            """确认整理"""
            if not texture_selections:
                messagebox.showinfo("提示", "至少需要选择一个贴图文件")
                return

            # 执行重命名
            success_count = 0
            errors = []

            for key, old_path in texture_selections.items():
                # 确定新文件名后缀
                suffix_map = {
                    "normal_file": "_N",
                    "albedo_file": "_A",
                    "metallic_file": "_M",
                    "roughness_file": "_R",
                    "specular_file": "_S",
                    "ao_file": "_AO",
                    "emission_file": "_E"
                }

                suffix = suffix_map.get(key, "")
                file_ext = os.path.splitext(old_path)[1]
                new_filename = f"{workdir_name}{suffix}{file_ext}"
                new_path = os.path.join(tex_folder, new_filename)

                try:
                    # 如果目标文件已存在，先删除
                    if os.path.exists(new_path) and new_path != old_path:
                        os.remove(new_path)
                        self.log_message(f"删除已存在的文件: {new_filename}")

                    # 重命名文件
                    if old_path != new_path:
                        os.rename(old_path, new_path)
                        self.log_message(f"重命名: {os.path.basename(old_path)} -> {new_filename}")
                        success_count += 1
                    else:
                        self.log_message(f"文件名已正确: {new_filename}")

                except Exception as e:
                    error_msg = f"{os.path.basename(old_path)}: {str(e)}"
                    errors.append(error_msg)
                    self.log_message(f"重命名失败: {error_msg}")

            # 显示结果
            if errors:
                messagebox.showwarning(
                    "部分成功",
                    f"成功重命名 {success_count} 个文件\n\n失败:\n" + "\n".join(errors)
                )
            else:
                messagebox.showinfo("成功", f"成功整理 {success_count} 个贴图文件!")

            dialog.destroy()

        def cancel_organize():
            """取消整理"""
            dialog.destroy()

        ttk.Button(bottom_frame, text="确定整理", command=confirm_organize).pack(side=tk.RIGHT, padx=5)
        ttk.Button(bottom_frame, text="取消", command=cancel_organize).pack(side=tk.RIGHT)

        # 提示信息
        ttk.Label(
            bottom_frame,
            text="提示: 点击左侧图片卡片选中，然后点击右侧对应类型的'选择当前'按钮进行分配",
            foreground="gray",
            font=("Arial", 8)
        ).pack(side=tk.LEFT)

    def clear_history(self):
        """清空历史记录"""
        confirm = messagebox.askyesno("确认", "确定要清空所有历史记录吗?")
        if confirm:
            self.task_history = []
            self.save_history()
            self.refresh_history()
            self.log_message("历史记录已清空")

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
        """设置工作目录并加载模型和图片"""
        workdir = self.workdir_entry.get().strip()

        if not workdir:
            messagebox.showwarning("警告", "请输入工作目录")
            return

        if not os.path.isdir(workdir):
            messagebox.showwarning("警告", "输入的路径不是有效的目录")
            return

        # 如果已经有工作目录，先清除旧的数据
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
        loaded_images = 0
        if os.path.exists(concepts_folder):
            loaded_images = self.load_workdir_images(concepts_folder)
            self.log_message(f"从01_Concepts加载了 {loaded_images} 张图片")

        # 加载04_UV文件夹中的obj模型
        uv_folder = os.path.join(workdir, "04_UV")
        model_loaded = self.load_uv_model(uv_folder)

        # 显示结果
        if loaded_images > 0 or model_loaded:
            messagebox.showinfo(
                "成功",
                f"工作目录已设置:\n{workdir}\n\n从01_Concepts加载了 {loaded_images} 张图片\n" +
                ("从04_UV加载了模型" if model_loaded else "未找到UV模型")
            )
        else:
            messagebox.showinfo(
                "成功",
                f"工作目录已设置:\n{workdir}\n\n注意: 未找到01_Concepts文件夹或04_UV模型"
            )

    def clear_workdir(self):
        """清除工作目录并移除数据"""
        if not self.current_workdir:
            messagebox.showinfo("提示", "当前没有设置工作目录")
            return

        confirm = messagebox.askyesno(
            "确认清除",
            f"确定要清除工作目录吗?\n{self.current_workdir}\n\n这将移除从工作目录加载的图片和模型"
        )

        if not confirm:
            return

        # 清空工作目录相关变量
        self.concept_images = []
        self.selected_concept_index = None
        self.current_workdir = None
        self.current_model_path = None
        self.current_model_data = None

        # 更新UI
        self.workdir_entry.delete(0, tk.END)
        self.workdir_status_label.config(text="状态: 未设置", foreground="gray")
        self.model_info_label.config(text="未选择模型", foreground="gray")

        # 禁用"上传当前"按钮
        self.upload_concept_as_prompt_btn.config(state=tk.DISABLED)
        self.upload_concept_as_style_btn.config(state=tk.DISABLED)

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
        """选择Concepts图片"""
        if index >= len(self.concept_images):
            return

        img_ref = self.concept_images[index]
        self.selected_concept_index = index

        # 这里可以将选中的图片用于纹理生成的提示词图片
        # 暂时只是标记选中状态
        file_name = os.path.basename(img_ref["path"])
        self.log_message(f"已选择图片: {file_name}")

        # 启用"上传当前"按钮
        self.upload_concept_as_prompt_btn.config(state=tk.NORMAL)
        self.upload_concept_as_style_btn.config(state=tk.NORMAL)

        # 刷新显示以更新选中状态
        self.refresh_concepts_display()

    def load_uv_model(self, uv_folder):
        """加载04_UV文件夹中的obj或fbx模型

        如果04_UV中没有模型，询问用户是否使用03_LowPoly中的模型
        如果03_LowPoly中有多个模型文件，让用户选择

        Returns:
            bool: 是否成功加载了模型
        """
        # 检查04_UV文件夹是否存在
        if not os.path.exists(uv_folder):
            self.log_message("未找到04_UV文件夹")
            # 尝试从03_LowPoly加载
            return self._try_load_from_lowpoly()

        # 搜索04_UV中的obj和fbx文件
        model_files = []
        try:
            for file in os.listdir(uv_folder):
                if file.lower().endswith(('.obj', '.fbx')):
                    model_files.append(os.path.join(uv_folder, file))
        except Exception as e:
            self.log_message(f"读取04_UV文件夹失败: {str(e)}")
            return self._try_load_from_lowpoly()

        if not model_files:
            self.log_message("04_UV文件夹中未找到obj或fbx文件")
            # 尝试从03_LowPoly加载
            return self._try_load_from_lowpoly()

        # 无论有几个模型文件，都让用户选择
        selected_file = self._show_model_selection_dialog(model_files, "04_UV")
        if not selected_file:
            return False

        # 加载选中的模型文件
        return self._load_obj_file(selected_file)

    def _try_load_from_lowpoly(self):
        """尝试从03_LowPoly加载模型"""
        # 询问用户是否使用低模
        result = messagebox.askyesno(
            "未找到UV模型",
            "04_UV文件夹中未找到obj或fbx模型\n\n是否使用03_LowPoly中的低模作为UV对象？"
        )

        if not result:
            self.log_message("用户取消从03_LowPoly加载模型")
            return False

        # 检查03_LowPoly文件夹
        lowpoly_folder = os.path.join(self.current_workdir, "03_LowPoly")

        if not os.path.exists(lowpoly_folder):
            messagebox.showwarning("警告", "未找到03_LowPoly文件夹")
            self.log_message("未找到03_LowPoly文件夹")
            return False

        # 搜索obj和fbx文件
        model_files = []
        try:
            for file in os.listdir(lowpoly_folder):
                if file.lower().endswith(('.obj', '.fbx')):
                    model_files.append(os.path.join(lowpoly_folder, file))
        except Exception as e:
            messagebox.showerror("错误", f"读取03_LowPoly文件夹失败:\n{str(e)}")
            self.log_message(f"读取03_LowPoly文件夹失败: {str(e)}")
            return False

        if not model_files:
            messagebox.showinfo("提示", "03_LowPoly文件夹中也未找到obj或fbx文件")
            self.log_message("03_LowPoly文件夹中未找到obj或fbx文件")
            return False

        # 无论有几个模型文件，都让用户选择
        self.log_message(f"从03_LowPoly找到 {len(model_files)} 个模型文件")
        selected_file = self._show_model_selection_dialog(model_files, "03_LowPoly")
        if not selected_file:
            return False

        # 加载选中的模型文件
        return self._load_obj_file(selected_file)

    def _show_model_selection_dialog(self, file_list, folder_name):
        """显示模型文件选择对话框

        Args:
            file_list: 文件路径列表
            folder_name: 文件夹名称（用于显示）

        Returns:
            选中的文件路径，如果取消则返回 None
        """
        dialog = tk.Toplevel(self.root)
        dialog.title(f"选择{folder_name}中的模型")
        dialog.geometry("600x400")
        dialog.transient(self.root)
        dialog.grab_set()

        # 说明
        file_count_text = "1 个模型文件" if len(file_list) == 1 else f"{len(file_list)} 个模型文件"
        ttk.Label(
            dialog,
            text=f"在{folder_name}文件夹中找到 {file_count_text}，请选择要使用的文件：",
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

    def _load_obj_file(self, file_path):
        """加载模型文件（obj或fbx）

        Args:
            file_path: 模型文件的完整路径

        Returns:
            bool: 是否成功加载
        """
        try:
            # 读取文件
            with open(file_path, 'rb') as f:
                self.current_model_data = f.read()

            self.current_model_path = file_path

            # 显示信息
            file_name = os.path.basename(file_path)
            file_size = len(self.current_model_data) / 1024  # KB
            self.model_info_label.config(
                text=f"已加载: {file_name} ({file_size:.1f} KB)",
                foreground="green"
            )

            # 启用上传按钮
            self.upload_model_btn.config(state=tk.NORMAL)

            self.log_message(f"已加载模型: {file_name}")
            return True

        except Exception as e:
            messagebox.showerror("错误", f"读取模型文件失败:\n{str(e)}")
            self.log_message(f"错误: 读取模型文件失败 - {str(e)}")
            return False

    def on_closing(self):
        """窗口关闭时的处理"""
        # 保存配置（不包括工作目录）
        self.save_config()
        self.log_message("已保存配置")
        # 关闭窗口
        self.root.destroy()

    # ========== 通道提取功能 ==========
    def extract_channels(self):
        """提取ORM贴图通道"""
        if not self.current_workdir:
            messagebox.showwarning("警告", "请先设置工作目录")
            return

        tex_folder = os.path.join(self.current_workdir, "05_Tex")
        if not os.path.exists(tex_folder):
            messagebox.showwarning("警告", f"05_Tex文件夹不存在:\n{tex_folder}")
            return

        # 获取文件夹中的所有图片文件
        image_extensions = ('.png', '.jpg', '.jpeg', '.tif', '.tiff', '.tga', '.exr', '.bmp')
        image_files = []

        try:
            for filename in os.listdir(tex_folder):
                if filename.lower().endswith(image_extensions):
                    full_path = os.path.join(tex_folder, filename)
                    image_files.append(full_path)
        except Exception as e:
            messagebox.showerror("错误", f"读取文件夹失败:\n{str(e)}")
            return

        if not image_files:
            messagebox.showinfo("提示", f"05_Tex文件夹中没有找到图片文件")
            return

        self.log_message(f"在05_Tex中找到 {len(image_files)} 个图片文件")

        # 显示通道提取对话框
        self._show_extract_channels_dialog(tex_folder, image_files)

    def _show_extract_channels_dialog(self, tex_folder, image_files):
        """显示通道提取对话框"""
        dialog = tk.Toplevel(self.root)
        dialog.title("提取ORM贴图通道")
        dialog.geometry("900x700")
        dialog.transient(self.root)
        dialog.grab_set()

        # 获取工作目录名作为前缀
        workdir_name = os.path.basename(self.current_workdir.rstrip(os.sep))

        # 说明
        ttk.Label(
            dialog,
            text=f"选择ORM贴图并提取单独通道\nORM格式: R=AO(环境光遮蔽), G=Roughness(粗糙度), B=Metallic(金属度)",
            padding=10,
            font=("Arial", 10, "bold")
        ).pack(fill=tk.X)

        # 主容器
        main_frame = ttk.Frame(dialog)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # === 源文件选择 ===
        source_frame = ttk.LabelFrame(main_frame, text="源ORM贴图", padding=10)
        source_frame.pack(fill=tk.X, pady=5)

        ttk.Label(source_frame, text="选择ORM文件:").pack(anchor=tk.W, pady=5)

        source_var = tk.StringVar()
        source_combo = ttk.Combobox(
            source_frame,
            textvariable=source_var,
            values=[os.path.basename(f) for f in image_files],
            state="readonly",
            width=60
        )
        source_combo.pack(fill=tk.X, pady=5)

        # 预览区域
        preview_frame = ttk.Frame(source_frame)
        preview_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        preview_label = tk.Label(preview_frame, text="未选择", bg="gray80", width=60, height=15)
        preview_label.pack()

        source_img_ref = [None]  # 存储PIL Image对象
        source_photo_ref = [None]  # 存储PhotoImage对象

        def on_source_select(event=None):
            selected_file = source_var.get()
            if not selected_file:
                return

            # 找到完整路径
            full_path = None
            for f in image_files:
                if os.path.basename(f) == selected_file:
                    full_path = f
                    break

            if not full_path:
                return

            try:
                # 加载并显示预览
                img = Image.open(full_path)
                source_img_ref[0] = img.copy()  # 保存原始图像

                # 创建缩略图
                display_img = img.copy()
                display_img.thumbnail((400, 400), Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(display_img)
                source_photo_ref[0] = photo

                preview_label.config(image=photo, text="")
                preview_label.image = photo

                self.log_message(f"已选择ORM贴图: {selected_file} (尺寸: {img.size})")

            except Exception as e:
                messagebox.showerror("错误", f"加载图片失败:\n{str(e)}")

        source_combo.bind("<<ComboboxSelected>>", on_source_select)

        # === 通道选择 ===
        channel_frame = ttk.LabelFrame(main_frame, text="提取通道", padding=10)
        channel_frame.pack(fill=tk.X, pady=5)

        ttk.Label(
            channel_frame,
            text="选择要提取的通道（可多选）:",
            font=("Arial", 9, "bold")
        ).pack(anchor=tk.W, pady=5)

        # 通道复选框
        channel_vars = {}
        channel_info = [
            ("r", "R - AO (环境光遮蔽)", "_AO"),
            ("g", "G - Roughness (粗糙度)", "_R"),
            ("b", "B - Metallic (金属度)", "_M"),
        ]

        for channel_key, channel_label, suffix in channel_info:
            var = tk.BooleanVar(value=False)
            channel_vars[channel_key] = (var, suffix)

            cb_frame = ttk.Frame(channel_frame)
            cb_frame.pack(fill=tk.X, pady=2)

            ttk.Checkbutton(
                cb_frame,
                text=channel_label,
                variable=var
            ).pack(side=tk.LEFT, padx=5)

            ttk.Label(
                cb_frame,
                text=f"→ {workdir_name}{suffix}.png",
                foreground="gray",
                font=("Arial", 8)
            ).pack(side=tk.LEFT, padx=10)

        # === 输出选项 ===
        output_frame = ttk.LabelFrame(main_frame, text="输出选项", padding=10)
        output_frame.pack(fill=tk.X, pady=5)

        grayscale_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            output_frame,
            text="输出为灰度图（推荐，节省空间）",
            variable=grayscale_var
        ).pack(anchor=tk.W, pady=5)

        overwrite_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            output_frame,
            text="覆盖已存在的文件",
            variable=overwrite_var
        ).pack(anchor=tk.W, pady=5)

        # === 底部按钮 ===
        bottom_frame = ttk.Frame(dialog)
        bottom_frame.pack(fill=tk.X, padx=10, pady=10)

        def extract_now():
            """执行提取"""
            if source_img_ref[0] is None:
                messagebox.showwarning("警告", "请先选择ORM贴图")
                return

            # 检查是否至少选择了一个通道
            selected_channels = [(k, v[1]) for k, v in channel_vars.items() if v[0].get()]
            if not selected_channels:
                messagebox.showwarning("警告", "请至少选择一个通道")
                return

            try:
                img = source_img_ref[0]
                img_rgb = img.convert('RGB')
                img_array = np.array(img_rgb)

                success_count = 0
                errors = []

                for channel_key, suffix in selected_channels:
                    # 提取通道
                    channel_map = {'r': 0, 'g': 1, 'b': 2}
                    channel_idx = channel_map[channel_key]
                    channel_data = img_array[:, :, channel_idx]

                    # 创建输出图像
                    if grayscale_var.get():
                        # 灰度图
                        output_img = Image.fromarray(channel_data, 'L')
                    else:
                        # RGB图（所有通道都是同一个值）
                        rgb_array = np.stack([channel_data, channel_data, channel_data], axis=2)
                        output_img = Image.fromarray(rgb_array, 'RGB')

                    # 保存文件
                    output_filename = f"{workdir_name}{suffix}.png"
                    output_path = os.path.join(tex_folder, output_filename)

                    # 检查是否覆盖
                    if os.path.exists(output_path) and not overwrite_var.get():
                        errors.append(f"{output_filename}: 文件已存在")
                        self.log_message(f"跳过 {output_filename} (已存在)")
                        continue

                    output_img.save(output_path, 'PNG')
                    success_count += 1
                    self.log_message(f"已提取 {channel_key.upper()} 通道 → {output_filename}")

                # 显示结果
                if errors:
                    messagebox.showwarning(
                        "部分成功",
                        f"成功提取 {success_count} 个通道\n\n失败:\n" + "\n".join(errors)
                    )
                else:
                    messagebox.showinfo("成功", f"成功提取 {success_count} 个通道!")
                    dialog.destroy()

            except Exception as e:
                messagebox.showerror("错误", f"提取失败:\n{str(e)}")
                self.log_message(f"提取通道失败: {str(e)}")

        def cancel_extract():
            """取消提取"""
            dialog.destroy()

        ttk.Button(bottom_frame, text="开始提取", command=extract_now, width=15).pack(side=tk.RIGHT, padx=5)
        ttk.Button(bottom_frame, text="取消", command=cancel_extract, width=15).pack(side=tk.RIGHT)

        # 提示信息
        ttk.Label(
            bottom_frame,
            text="提示: ORM格式通常为 R=AO, G=Roughness, B=Metallic",
            foreground="gray",
            font=("Arial", 8)
        ).pack(side=tk.LEFT)

    # ========== 法线图合并功能 ==========
    def merge_normal_maps(self):
        """合并法线图"""
        if not self.current_workdir:
            messagebox.showwarning("警告", "请先设置工作目录")
            return

        tex_folder = os.path.join(self.current_workdir, "05_Tex")
        if not os.path.exists(tex_folder):
            messagebox.showwarning("警告", f"05_Tex文件夹不存在:\n{tex_folder}")
            return

        # 获取文件夹中的所有图片文件
        image_extensions = ('.png', '.jpg', '.jpeg', '.tif', '.tiff', '.tga', '.exr', '.bmp')
        image_files = []

        try:
            for filename in os.listdir(tex_folder):
                if filename.lower().endswith(image_extensions):
                    full_path = os.path.join(tex_folder, filename)
                    image_files.append(full_path)
        except Exception as e:
            messagebox.showerror("错误", f"读取文件夹失败:\n{str(e)}")
            return

        if not image_files:
            messagebox.showinfo("提示", f"05_Tex文件夹中没有找到图片文件")
            return

        self.log_message(f"在05_Tex中找到 {len(image_files)} 个图片文件")

        # 显示合并对话框
        self._show_merge_normal_dialog(tex_folder, image_files)

    def _blend_normal_maps_rnm(self, normal1, normal2, blend_factor):
        """使用RNM（Reoriented Normal Mapping）方法混合两个法线图

        Args:
            normal1: 第一个法线图 (numpy array, shape: [H, W, 3], range: [0, 255])
            normal2: 第二个法线图 (numpy array, shape: [H, W, 3], range: [0, 255])
            blend_factor: 混合因子 (0.0 = 只有normal1, 1.0 = 只有normal2)

        Returns:
            混合后的法线图 (numpy array, shape: [H, W, 3], range: [0, 255])
        """
        # 转换到 [-1, 1] 范围
        n1 = (normal1.astype(np.float32) / 255.0) * 2.0 - 1.0
        n2 = (normal2.astype(np.float32) / 255.0) * 2.0 - 1.0

        # 使用blend_factor调整第二个法线图的影响
        # 当blend_factor=0时，n2的影响为0（flat normal）
        # 当blend_factor=1时，n2完全影响
        n2_adjusted = n2 * blend_factor
        # 将未使用的部分设为flat normal (0, 0, 1)
        n2_adjusted[:, :, 2] = n2_adjusted[:, :, 2] * blend_factor + (1.0 - blend_factor)

        # RNM混合算法
        n1[:, :, 2] += 1.0
        n2_adjusted[:, :, :2] = -n2_adjusted[:, :, :2]

        # 计算点积
        dot_product = np.sum(n1 * n2_adjusted, axis=2, keepdims=True)

        # 避免除以零
        n1_z = np.maximum(n1[:, :, 2:3], 0.0001)

        # RNM公式
        result = n1 * dot_product / n1_z - n2_adjusted

        # 归一化
        length = np.sqrt(np.sum(result * result, axis=2, keepdims=True))
        length = np.maximum(length, 0.0001)  # 避免除以零
        result = result / length

        # 转换回 [0, 255] 范围
        result = ((result + 1.0) * 0.5 * 255.0).clip(0, 255).astype(np.uint8)

        return result

    def _show_merge_normal_dialog(self, tex_folder, image_files):
        """显示法线图合并对话框"""
        dialog = tk.Toplevel(self.root)
        dialog.title("合并法线图")
        dialog.geometry("1200x800")
        dialog.transient(self.root)
        dialog.grab_set()

        # 获取工作目录名作为前缀
        workdir_name = os.path.basename(self.current_workdir.rstrip(os.sep))

        # 说明
        ttk.Label(
            dialog,
            text=f"选择两张法线图进行合并，调整混合程度后预览并保存\n输出文件名: {workdir_name}_N.png",
            padding=10,
            font=("Arial", 10, "bold")
        ).pack(fill=tk.X)

        # 主容器
        main_container = ttk.PanedWindow(dialog, orient=tk.HORIZONTAL)
        main_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # 左侧：图片选择
        left_panel = ttk.Frame(main_container)
        main_container.add(left_panel, weight=1)

        # 右侧：预览和控制
        right_panel = ttk.Frame(main_container)
        main_container.add(right_panel, weight=1)

        # === 左侧面板 ===
        # 法线图A选择
        normal_a_frame = ttk.LabelFrame(left_panel, text="法线图 A（基础）", padding=10)
        normal_a_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        normal_a_canvas = tk.Canvas(normal_a_frame, bg="gray95", height=200, highlightthickness=1)
        normal_a_canvas.pack(fill=tk.BOTH, expand=True)

        normal_a_var = tk.StringVar()
        normal_a_img_ref = [None]  # 存储PIL Image对象
        normal_a_photo_ref = [None]  # 存储PhotoImage对象

        def create_image_selector(parent_canvas, image_files, var_holder, img_ref, photo_ref, label_text):
            """创建图片选择器"""
            frame = ttk.Frame(parent_canvas)

            ttk.Label(frame, text="选择文件:").pack(anchor=tk.W, pady=5)

            combo_frame = ttk.Frame(frame)
            combo_frame.pack(fill=tk.X, pady=5)

            combo = ttk.Combobox(
                combo_frame,
                textvariable=var_holder,
                values=[os.path.basename(f) for f in image_files],
                state="readonly",
                width=40
            )
            combo.pack(side=tk.LEFT, fill=tk.X, expand=True)

            # 预览区域
            preview_label = tk.Label(frame, text="未选择", bg="gray80", width=30, height=10)
            preview_label.pack(pady=10)

            def on_select(event=None):
                selected_file = var_holder.get()
                if not selected_file:
                    return

                # 找到完整路径
                full_path = None
                for f in image_files:
                    if os.path.basename(f) == selected_file:
                        full_path = f
                        break

                if not full_path:
                    return

                try:
                    # 加载并显示预览
                    img = Image.open(full_path)
                    img_ref[0] = img.copy()  # 保存原始图像

                    # 创建缩略图
                    img.thumbnail((250, 250), Image.Resampling.LANCZOS)
                    photo = ImageTk.PhotoImage(img)
                    photo_ref[0] = photo

                    preview_label.config(image=photo, text="")
                    preview_label.image = photo

                    # 触发预览更新
                    update_preview()

                except Exception as e:
                    messagebox.showerror("错误", f"加载图片失败:\n{str(e)}")

            combo.bind("<<ComboboxSelected>>", on_select)

            return frame

        # 法线图B选择
        normal_b_frame = ttk.LabelFrame(left_panel, text="法线图 B（细节）", padding=10)
        normal_b_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        normal_b_canvas = tk.Canvas(normal_b_frame, bg="gray95", height=200, highlightthickness=1)
        normal_b_canvas.pack(fill=tk.BOTH, expand=True)

        normal_b_var = tk.StringVar()
        normal_b_img_ref = [None]
        normal_b_photo_ref = [None]

        # 创建选择器
        selector_a = create_image_selector(
            normal_a_canvas, image_files, normal_a_var,
            normal_a_img_ref, normal_a_photo_ref, "法线图 A"
        )
        normal_a_canvas.create_window((10, 10), window=selector_a, anchor=tk.NW)

        selector_b = create_image_selector(
            normal_b_canvas, image_files, normal_b_var,
            normal_b_img_ref, normal_b_photo_ref, "法线图 B"
        )
        normal_b_canvas.create_window((10, 10), window=selector_b, anchor=tk.NW)

        # === 右侧面板 ===
        # 控制区
        control_frame = ttk.LabelFrame(right_panel, text="混合控制", padding=10)
        control_frame.pack(fill=tk.X, pady=5)

        ttk.Label(control_frame, text="混合程度（B的影响）:").pack(anchor=tk.W, pady=5)

        blend_var = tk.DoubleVar(value=0.5)
        blend_value_label = ttk.Label(control_frame, text="50%", font=("Arial", 10, "bold"))
        blend_value_label.pack(anchor=tk.W)

        def on_blend_change(val):
            blend_value_label.config(text=f"{int(float(val) * 100)}%")
            update_preview()

        blend_slider = ttk.Scale(
            control_frame,
            from_=0.0,
            to=1.0,
            orient=tk.HORIZONTAL,
            variable=blend_var,
            command=on_blend_change
        )
        blend_slider.pack(fill=tk.X, pady=5)

        # 预览按钮
        preview_btn = ttk.Button(
            control_frame,
            text="刷新预览",
            command=lambda: update_preview()
        )
        preview_btn.pack(pady=10)

        # 预览区
        preview_frame = ttk.LabelFrame(right_panel, text="合并预览", padding=10)
        preview_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        preview_canvas = tk.Canvas(preview_frame, bg="gray90", highlightthickness=1)
        preview_canvas.pack(fill=tk.BOTH, expand=True)

        preview_image_label = tk.Label(preview_canvas, text="选择两张法线图后自动预览", bg="gray90")
        preview_image_label.pack(expand=True)

        merged_result = [None]  # 存储合并结果
        preview_photo = [None]  # 存储预览PhotoImage

        def update_preview():
            """更新预览"""
            if normal_a_img_ref[0] is None or normal_b_img_ref[0] is None:
                return

            try:
                # 确保两张图片尺寸一致
                img_a = normal_a_img_ref[0]
                img_b = normal_b_img_ref[0]

                if img_a.size != img_b.size:
                    # 调整B的尺寸匹配A
                    img_b = img_b.resize(img_a.size, Image.Resampling.LANCZOS)
                    self.log_message(f"调整法线图B尺寸为: {img_a.size}")

                # 转换为numpy数组
                arr_a = np.array(img_a.convert('RGB'))
                arr_b = np.array(img_b.convert('RGB'))

                # 执行混合
                blend_factor = blend_var.get()
                self.log_message(f"开始合并法线图，混合程度: {blend_factor:.2f}")

                merged_arr = self._blend_normal_maps_rnm(arr_a, arr_b, blend_factor)

                # 转换回PIL Image
                merged_img = Image.fromarray(merged_arr, 'RGB')
                merged_result[0] = merged_img

                # 创建预览
                preview_img = merged_img.copy()
                preview_img.thumbnail((500, 500), Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(preview_img)
                preview_photo[0] = photo

                preview_image_label.config(image=photo, text="")
                preview_image_label.image = photo

                self.log_message("预览更新成功")

            except Exception as e:
                messagebox.showerror("错误", f"预览失败:\n{str(e)}")
                self.log_message(f"预览失败: {str(e)}")

        # 底部按钮
        bottom_frame = ttk.Frame(dialog)
        bottom_frame.pack(fill=tk.X, padx=10, pady=10)

        def save_merged():
            """保存合并结果"""
            if merged_result[0] is None:
                messagebox.showwarning("警告", "请先选择法线图并预览")
                return

            # 默认保存路径
            output_filename = f"{workdir_name}_N.png"
            output_path = os.path.join(tex_folder, output_filename)

            # 如果文件存在，询问是否覆盖
            if os.path.exists(output_path):
                result = messagebox.askyesno(
                    "文件已存在",
                    f"文件已存在:\n{output_filename}\n\n是否覆盖?"
                )
                if not result:
                    return

            try:
                # 保存为PNG格式
                merged_result[0].save(output_path, 'PNG')
                self.log_message(f"法线图已保存: {output_path}")
                messagebox.showinfo("成功", f"法线图已保存:\n{output_filename}")
                dialog.destroy()

            except Exception as e:
                messagebox.showerror("错误", f"保存失败:\n{str(e)}")
                self.log_message(f"保存失败: {str(e)}")

        def cancel_merge():
            """取消合并"""
            dialog.destroy()

        ttk.Button(bottom_frame, text="保存", command=save_merged, width=15).pack(side=tk.RIGHT, padx=5)
        ttk.Button(bottom_frame, text="取消", command=cancel_merge, width=15).pack(side=tk.RIGHT)

        # 提示信息
        ttk.Label(
            bottom_frame,
            text="提示: 混合程度 0% = 只有A，100% = A和B完全混合",
            foreground="gray",
            font=("Arial", 8)
        ).pack(side=tk.LEFT)


def main():
    """主函数"""
    root = tk.Tk()
    app = TextureGeneratorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
