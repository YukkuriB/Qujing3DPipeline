# -*- coding: utf-8 -*-
"""
3D Model to OBJ Converter Tool
3D模型转OBJ转换工具
功能：
- 将GLB/GLTF/FBX文件转换为OBJ格式
- 自动导出材质和纹理
- 支持批量转换
- 提供多种转换选项
- 支持命令行参数启动
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import os
import json
import shutil
from datetime import datetime
import threading
import trimesh
import numpy as np
from PIL import Image, ImageTk
import sys
import argparse


class ModelConvertOBJApp:
    """3D模型转OBJ转换应用（支持GLB/GLTF/FBX）"""

    # 支持的文件格式
    SUPPORTED_FORMATS = {
        '.glb': 'GLB',
        '.gltf': 'GLTF',
        '.fbx': 'FBX'
    }

    def __init__(self, root, input_file=None, auto_convert=False):
        self.root = root
        self.root.title("曲径 - 3D模型转OBJ")
        self.root.geometry("1200x867")  # 高度+67px适应header

        # 设置窗口图标
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Assets", "QujingIcon.png")
        if os.path.exists(icon_path):
            icon_image = Image.open(icon_path)
            icon_photo = ImageTk.PhotoImage(icon_image)
            self.root.iconphoto(True, icon_photo)
            self._icon_photo = icon_photo  # 保持引用防止垃圾回收

        # 配置
        self.config_file = "glb_converter_config.json"
        self.input_file = input_file  # 支持外部传入
        self.output_folder = None
        self.work_directory = None
        self.auto_convert = auto_convert  # 自动转换标志

        # 转换统计
        self.conversion_stats = {
            "total": 0,
            "success": 0,
            "failed": 0
        }

        # 加载配置
        self.load_config()

        # 创建界面
        self.setup_ui()

        # 如果外部传入了文件，自动加载并处理
        if self.input_file and os.path.exists(self.input_file):
            self.root.after(100, self.auto_load_file)

    def setup_ui(self):
        """创建用户界面"""
        # Header栏 - 67px高，白底，贯通左右
        header_frame = tk.Frame(self.root, height=67, bg='white')
        header_frame.pack(fill=tk.X, side=tk.TOP)
        header_frame.pack_propagate(False)

        # 左侧：职能文字标签
        func_label = tk.Label(header_frame, text="格式转换",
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

        # 左侧面板（配置和设置）
        left_panel = ttk.Frame(main_container)
        main_container.add(left_panel, weight=1)

        # 右侧面板（日志输出）
        right_panel = ttk.Frame(main_container)
        main_container.add(right_panel, weight=1)

        # ========== 左侧面板 ==========
        self.setup_file_section(left_panel)
        self.setup_conversion_settings(left_panel)
        self.setup_action_section(left_panel)

        # ========== 右侧面板 ==========
        self.setup_preview_section(right_panel)
        self.setup_log_section(right_panel)

    def setup_file_section(self, parent):
        """文件选择区域"""
        file_frame = ttk.LabelFrame(parent, text="输入/输出设置", padding=10)
        file_frame.pack(fill=tk.X, padx=5, pady=5)

        # 工作目录
        ttk.Label(file_frame, text="工作目录:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.workdir_entry = ttk.Entry(file_frame, width=35)
        self.workdir_entry.grid(row=0, column=1, sticky=tk.EW, padx=5)
        ttk.Button(file_frame, text="粘贴", command=self.paste_workdir).grid(row=0, column=2, padx=2)
        ttk.Button(file_frame, text="浏览", command=self.browse_workdir).grid(row=0, column=3, padx=2)

        # 输入文件
        ttk.Label(file_frame, text="输入文件:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.input_entry = ttk.Entry(file_frame, width=35)
        self.input_entry.grid(row=1, column=1, sticky=tk.EW, padx=5)
        ttk.Button(file_frame, text="浏览", command=self.select_input).grid(row=1, column=2, columnspan=2, padx=5)

        # 输出文件夹
        ttk.Label(file_frame, text="输出文件夹:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.output_entry = ttk.Entry(file_frame, width=35)
        self.output_entry.grid(row=2, column=1, sticky=tk.EW, padx=5)
        ttk.Button(file_frame, text="浏览", command=self.select_output).grid(row=2, column=2, columnspan=2, padx=5)

        # 文件信息显示
        self.file_info_label = ttk.Label(file_frame, text="未选择工作目录", foreground="gray")
        self.file_info_label.grid(row=3, column=0, columnspan=4, sticky=tk.W, pady=5)

        file_frame.columnconfigure(1, weight=1)

    def setup_conversion_settings(self, parent):
        """转换参数设置区域"""
        settings_frame = ttk.LabelFrame(parent, text="转换选项", padding=10)
        settings_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 创建可滚动区域
        canvas = tk.Canvas(settings_frame)
        scrollbar = ttk.Scrollbar(settings_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        row = 0

        # 导出纹理选项
        ttk.Label(scrollable_frame, text="纹理导出:", font=("Arial", 9, "bold")).grid(
            row=row, column=0, columnspan=2, sticky=tk.W, pady=(5, 3))
        row += 1

        self.export_textures_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(scrollable_frame, text="导出纹理文件到textures文件夹",
                       variable=self.export_textures_var).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=3)
        row += 1

        self.export_mtl_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(scrollable_frame, text="生成MTL材质文件",
                       variable=self.export_mtl_var).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=3)
        row += 1

        # 分隔符
        ttk.Separator(scrollable_frame, orient='horizontal').grid(
            row=row, column=0, columnspan=2, sticky=tk.EW, pady=10)
        row += 1

        # 网格处理选项
        ttk.Label(scrollable_frame, text="网格处理:", font=("Arial", 9, "bold")).grid(
            row=row, column=0, columnspan=2, sticky=tk.W, pady=(5, 3))
        row += 1

        self.merge_vertices_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(scrollable_frame, text="合并重复顶点",
                       variable=self.merge_vertices_var).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=3)
        row += 1

        self.process_normals_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(scrollable_frame, text="处理法线数据",
                       variable=self.process_normals_var).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=3)
        row += 1

        # 分隔符
        ttk.Separator(scrollable_frame, orient='horizontal').grid(
            row=row, column=0, columnspan=2, sticky=tk.EW, pady=10)
        row += 1

        # 坐标系转换
        ttk.Label(scrollable_frame, text="坐标系转换:", font=("Arial", 9, "bold")).grid(
            row=row, column=0, columnspan=2, sticky=tk.W, pady=(5, 3))
        row += 1

        ttk.Label(scrollable_frame, text="坐标系:").grid(row=row, column=0, sticky=tk.W, pady=3)
        self.coordinate_system_var = tk.StringVar(value="keep")
        coord_frame = ttk.Frame(scrollable_frame)
        coord_frame.grid(row=row, column=1, sticky=tk.W, padx=5, pady=3)
        ttk.Radiobutton(coord_frame, text="保持原样", variable=self.coordinate_system_var,
                       value="keep").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(coord_frame, text="Y-Up", variable=self.coordinate_system_var,
                       value="y_up").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(coord_frame, text="Z-Up", variable=self.coordinate_system_var,
                       value="z_up").pack(side=tk.LEFT, padx=5)
        row += 1

        # 缩放
        ttk.Label(scrollable_frame, text="缩放比例:").grid(row=row, column=0, sticky=tk.W, pady=3)
        self.scale_var = tk.StringVar(value="1.0")
        ttk.Entry(scrollable_frame, textvariable=self.scale_var, width=15).grid(
            row=row, column=1, sticky=tk.W, padx=5, pady=3)
        row += 1

        # 分隔符
        ttk.Separator(scrollable_frame, orient='horizontal').grid(
            row=row, column=0, columnspan=2, sticky=tk.EW, pady=10)
        row += 1

        # 文件命名
        ttk.Label(scrollable_frame, text="输出设置:", font=("Arial", 9, "bold")).grid(
            row=row, column=0, columnspan=2, sticky=tk.W, pady=(5, 3))
        row += 1

        ttk.Label(scrollable_frame, text="OBJ文件名:").grid(row=row, column=0, sticky=tk.W, pady=3)
        self.output_name_var = tk.StringVar(value="model")
        ttk.Entry(scrollable_frame, textvariable=self.output_name_var, width=20).grid(
            row=row, column=1, sticky=tk.W, padx=5, pady=3)
        row += 1

        self.overwrite_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(scrollable_frame, text="覆盖已存在的文件",
                       variable=self.overwrite_var).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=3)
        row += 1

        # 分隔符
        ttk.Separator(scrollable_frame, orient='horizontal').grid(
            row=row, column=0, columnspan=2, sticky=tk.EW, pady=10)
        row += 1

        # 快速预设
        ttk.Label(scrollable_frame, text="快速预设:", font=("Arial", 9, "bold")).grid(
            row=row, column=0, sticky=tk.W, pady=3)
        preset_frame = ttk.Frame(scrollable_frame)
        preset_frame.grid(row=row, column=1, sticky=tk.W, padx=5, pady=3)
        ttk.Button(preset_frame, text="标准", command=lambda: self.apply_preset("standard")).pack(side=tk.LEFT, padx=2)
        ttk.Button(preset_frame, text="高质量", command=lambda: self.apply_preset("high")).pack(side=tk.LEFT, padx=2)
        ttk.Button(preset_frame, text="快速", command=lambda: self.apply_preset("fast")).pack(side=tk.LEFT, padx=2)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def setup_action_section(self, parent):
        """操作按钮区域"""
        action_frame = ttk.Frame(parent, padding=10)
        action_frame.pack(fill=tk.X, padx=5, pady=5)

        self.convert_btn = ttk.Button(
            action_frame,
            text="开始转换",
            command=self.start_conversion,
            state=tk.DISABLED
        )
        self.convert_btn.pack(fill=tk.X, pady=5)

        self.batch_btn = ttk.Button(
            action_frame,
            text="批量转换文件夹",
            command=self.batch_conversion,
            state=tk.NORMAL
        )
        self.batch_btn.pack(fill=tk.X, pady=5)

    def setup_preview_section(self, parent):
        """预览信息区域"""
        preview_frame = ttk.LabelFrame(parent, text="模型信息", padding=10)
        preview_frame.pack(fill=tk.X, padx=5, pady=5)

        info_frame = ttk.Frame(preview_frame)
        info_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(info_frame, text="文件名:", font=("Arial", 9, "bold")).grid(
            row=0, column=0, sticky=tk.W, pady=3)
        self.filename_label = ttk.Label(info_frame, text="-", foreground="gray")
        self.filename_label.grid(row=0, column=1, sticky=tk.W, padx=5, pady=3)

        ttk.Label(info_frame, text="顶点数:", font=("Arial", 9, "bold")).grid(
            row=1, column=0, sticky=tk.W, pady=3)
        self.vertices_label = ttk.Label(info_frame, text="-", foreground="gray")
        self.vertices_label.grid(row=1, column=1, sticky=tk.W, padx=5, pady=3)

        ttk.Label(info_frame, text="面数:", font=("Arial", 9, "bold")).grid(
            row=2, column=0, sticky=tk.W, pady=3)
        self.faces_label = ttk.Label(info_frame, text="-", foreground="gray")
        self.faces_label.grid(row=2, column=1, sticky=tk.W, padx=5, pady=3)

        ttk.Label(info_frame, text="纹理:", font=("Arial", 9, "bold")).grid(
            row=3, column=0, sticky=tk.W, pady=3)
        self.textures_label = ttk.Label(info_frame, text="-", foreground="gray")
        self.textures_label.grid(row=3, column=1, sticky=tk.W, padx=5, pady=3)

        ttk.Label(info_frame, text="材质:", font=("Arial", 9, "bold")).grid(
            row=4, column=0, sticky=tk.W, pady=3)
        self.materials_label = ttk.Label(info_frame, text="-", foreground="gray")
        self.materials_label.grid(row=4, column=1, sticky=tk.W, padx=5, pady=3)

        info_frame.columnconfigure(1, weight=1)

    def setup_log_section(self, parent):
        """日志输出区域"""
        log_frame = ttk.LabelFrame(parent, text="转换日志", padding=10)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.log_text = scrolledtext.ScrolledText(log_frame, wrap=tk.WORD, font=("Courier", 9))
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # 按钮框架
        btn_frame = ttk.Frame(log_frame)
        btn_frame.pack(fill=tk.X, pady=5)

        ttk.Button(btn_frame, text="清空日志", command=self.clear_log).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="保存日志", command=self.save_log).pack(side=tk.LEFT, padx=5)

    # ========== 配置管理 ==========
    def load_config(self):
        """加载配置"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    # 可以在这里加载上次的设置
            except Exception as e:
                print(f"加载配置失败: {e}")

    def save_config(self):
        """保存配置"""
        try:
            config = {
                "last_output_folder": self.output_folder,
                "export_textures": self.export_textures_var.get(),
                "export_mtl": self.export_mtl_var.get()
            }
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存配置失败: {e}")

    def auto_load_file(self):
        """自动加载外部传入的文件"""
        if not self.input_file or not os.path.exists(self.input_file):
            return

        try:
            # 设置输入文件
            self.input_entry.delete(0, tk.END)
            self.input_entry.insert(0, self.input_file)

            # 自动设置输出路径到同一目录
            base_dir = os.path.dirname(self.input_file)
            base_name = os.path.splitext(os.path.basename(self.input_file))[0]
            self.output_folder = base_dir
            self.output_entry.delete(0, tk.END)
            self.output_entry.insert(0, base_dir)

            # 设置输出文件名
            self.output_name_var.set(base_name)

            # 分析文件
            self.analyze_model_file(self.input_file)

            # 更新按钮状态
            self.update_button_states()

            self.log_message(f"已自动加载文件: {os.path.basename(self.input_file)}")
            self.log_message(f"输出目录: {base_dir}")

            # 如果设置了自动转换标志，自动开始转换
            if self.auto_convert:
                self.log_message("自动转换模式：即将开始转换...")
                self.root.after(500, self.start_conversion)

        except Exception as e:
            self.log_message(f"自动加载文件失败: {str(e)}")
            messagebox.showerror("错误", f"自动加载文件失败:\n{str(e)}")

    # ========== 工作目录管理 ==========
    def paste_workdir(self):
        """从剪贴板粘贴工作目录"""
        try:
            workdir = self.root.clipboard_get()
            if workdir and os.path.exists(workdir):
                self.set_workdir(workdir)
            else:
                messagebox.showwarning("警告", "剪贴板内容不是有效的路径")
        except Exception as e:
            messagebox.showerror("错误", f"粘贴失败: {str(e)}")

    def browse_workdir(self):
        """浏览选择工作目录"""
        folder_path = filedialog.askdirectory(title="选择工作目录")
        if folder_path:
            self.set_workdir(folder_path)

    def set_workdir(self, workdir):
        """设置工作目录并自动查找3D模型文件"""
        self.work_directory = workdir
        self.workdir_entry.delete(0, tk.END)
        self.workdir_entry.insert(0, workdir)

        # 查找 02_HighPoly 文件夹
        highpoly_folder = os.path.join(workdir, "02_HighPoly")

        if not os.path.exists(highpoly_folder):
            self.file_info_label.config(
                text=f"✗ 未找到 02_HighPoly 文件夹",
                foreground="red"
            )
            self.log_message(f"警告: 在 {workdir} 中未找到 02_HighPoly 文件夹")
            return

        # 查找支持的3D模型文件（GLB/GLTF/FBX）
        model_files = [f for f in os.listdir(highpoly_folder)
                       if os.path.splitext(f.lower())[1] in self.SUPPORTED_FORMATS]

        if not model_files:
            self.file_info_label.config(
                text=f"✗ 02_HighPoly 文件夹中未找到支持的3D模型文件",
                foreground="orange"
            )
            self.log_message(f"警告: 02_HighPoly 文件夹中未找到GLB/GLTF/FBX文件")
            return

        # 使用第一个模型文件
        model_file = os.path.join(highpoly_folder, model_files[0])
        self.input_file = model_file
        self.input_entry.delete(0, tk.END)
        self.input_entry.insert(0, model_file)

        # 设置输出目录到 02_HighPoly 文件夹（同一个文件夹）
        output_folder = highpoly_folder
        self.output_folder = output_folder
        self.output_entry.delete(0, tk.END)
        self.output_entry.insert(0, output_folder)

        # 设置输出文件名
        base_name = os.path.splitext(model_files[0])[0]
        self.output_name_var.set(base_name)

        # 分析文件
        self.analyze_model_file(model_file)

        # 更新状态
        self.update_button_states()

        # 获取文件格式
        file_ext = os.path.splitext(model_files[0])[1].lower()
        format_name = self.SUPPORTED_FORMATS.get(file_ext, '3D模型')
        file_count_msg = f"找到 {len(model_files)} 个3D模型文件" if len(model_files) > 1 else f"找到 1 个{format_name}文件"
        self.file_info_label.config(
            text=f"✓ {file_count_msg}，已自动选择: {model_files[0]}",
            foreground="green"
        )
        self.log_message(f"已设置工作目录: {workdir}")
        self.log_message(f"输入文件: {model_files[0]} ({format_name}格式)")
        self.log_message(f"输出目录: 02_HighPoly")

        if len(model_files) > 1:
            self.log_message(f"提示: 发现多个3D模型文件，已选择第一个。其他文件: {', '.join(model_files[1:])}")

    # ========== 文件选择 ==========
    def select_input(self):
        """选择输入文件"""
        file_path = filedialog.askopenfilename(
            title="选择3D模型文件",
            filetypes=[
                ("所有支持的格式", "*.glb *.gltf *.fbx"),
                ("GLB文件", "*.glb"),
                ("GLTF文件", "*.gltf"),
                ("FBX文件", "*.fbx"),
                ("所有文件", "*.*")
            ]
        )
        if file_path:
            self.input_file = file_path
            self.input_entry.delete(0, tk.END)
            self.input_entry.insert(0, file_path)

            # 自动设置输出路径
            base_dir = os.path.dirname(file_path)
            base_name = os.path.splitext(os.path.basename(file_path))[0]
            output_path = os.path.join(base_dir, f"{base_name}_obj")
            self.output_folder = output_path
            self.output_entry.delete(0, tk.END)
            self.output_entry.insert(0, output_path)

            # 设置输出文件名
            self.output_name_var.set(base_name)

            # 分析文件
            self.analyze_model_file(file_path)

            self.update_button_states()

            # 获取文件格式名称
            file_ext = os.path.splitext(file_path)[1].lower()
            format_name = self.SUPPORTED_FORMATS.get(file_ext, '3D模型')
            self.log_message(f"已选择输入文件: {os.path.basename(file_path)} ({format_name}格式)")

    def select_output(self):
        """选择输出文件夹"""
        folder_path = filedialog.askdirectory(title="选择输出文件夹")
        if folder_path:
            self.output_folder = folder_path
            self.output_entry.delete(0, tk.END)
            self.output_entry.insert(0, folder_path)
            self.update_button_states()

    def update_button_states(self):
        """更新按钮状态"""
        input_valid = self.input_file and os.path.exists(self.input_file)
        output_valid = self.output_folder is not None

        if input_valid and output_valid:
            self.convert_btn.config(state=tk.NORMAL)
        else:
            self.convert_btn.config(state=tk.DISABLED)

    def analyze_model_file(self, file_path):
        """���析3D模型文件并显示信息"""
        try:
            self.log_message(f"正在分析文件: {os.path.basename(file_path)}")

            file_ext = os.path.splitext(file_path)[1].lower()
            format_name = self.SUPPORTED_FORMATS.get(file_ext, '未知')

            # 根据文件格式加载
            if file_ext == '.fbx':
                scene = self._load_fbx_file(file_path)
            else:
                # GLB/GLTF 使用 trimesh 加载
                scene = trimesh.load(file_path, force='scene')

            # 统计信息
            total_vertices = 0
            total_faces = 0
            texture_count = 0
            material_count = 0

            if isinstance(scene, trimesh.Scene):
                for geometry in scene.geometry.values():
                    if hasattr(geometry, 'vertices'):
                        total_vertices += len(geometry.vertices)
                    if hasattr(geometry, 'faces'):
                        total_faces += len(geometry.faces)

                # 统计纹理和材质
                if hasattr(scene, 'graph'):
                    material_count = len(scene.graph.nodes)

                # 尝试获取纹理信息
                for geometry in scene.geometry.values():
                    if hasattr(geometry, 'visual') and geometry.visual is not None:
                        if hasattr(geometry.visual, 'material'):
                            material_count += 1
                        if hasattr(geometry.visual, 'material') and hasattr(geometry.visual.material, 'image'):
                            texture_count += 1
            else:
                if hasattr(scene, 'vertices'):
                    total_vertices = len(scene.vertices)
                if hasattr(scene, 'faces'):
                    total_faces = len(scene.faces)

            # 更新UI
            self.filename_label.config(text=os.path.basename(file_path), foreground="blue")
            self.vertices_label.config(text=f"{total_vertices:,}", foreground="blue")
            self.faces_label.config(text=f"{total_faces:,}", foreground="blue")
            self.textures_label.config(
                text=f"{texture_count} 个" if texture_count > 0 else "无",
                foreground="green" if texture_count > 0 else "gray"
            )
            self.materials_label.config(
                text=f"{material_count} 个" if material_count > 0 else "无",
                foreground="green" if material_count > 0 else "gray"
            )

            self.file_info_label.config(
                text=f"✓ 文件分析完成 - {total_vertices:,} 顶点, {total_faces:,} 面",
                foreground="green"
            )

            self.log_message(f"分析完成 - 顶点: {total_vertices:,}, 面: {total_faces:,}")

        except Exception as e:
            self.log_message(f"✗ 分析文件失败: {str(e)}")
            self.file_info_label.config(text=f"✗ 分析失败: {str(e)}", foreground="red")

    def _load_fbx_file(self, file_path):
        """加载FBX文件，返回trimesh Scene对象"""
        try:
            # 尝试使用 pyassimp 加载 FBX
            import pyassimp
            import pyassimp.postprocess

            self.log_message("使用 pyassimp 加载 FBX 文件...")

            with pyassimp.load(file_path,
                              processing=pyassimp.postprocess.aiProcess_Triangulate |
                                        pyassimp.postprocess.aiProcess_GenNormals) as scene:
                meshes = []
                for mesh in scene.meshes:
                    vertices = mesh.vertices
                    faces = mesh.faces

                    # 创建 trimesh 对象
                    tm = trimesh.Trimesh(
                        vertices=vertices,
                        faces=faces,
                        process=False
                    )

                    # 添加法线（如果有）
                    if mesh.normals is not None and len(mesh.normals) > 0:
                        tm.vertex_normals = mesh.normals

                    meshes.append(tm)

                if len(meshes) == 1:
                    return meshes[0]
                elif len(meshes) > 1:
                    return trimesh.Scene(geometry={f"mesh_{i}": m for i, m in enumerate(meshes)})
                else:
                    raise Exception("FBX文件中没有找到有效的网格数据")

        except ImportError:
            self.log_message("⚠ pyassimp 未安装，尝试使用 Blender 脚本转换...")
            return self._load_fbx_via_blender(file_path)
        except Exception as e:
            self.log_message(f"⚠ pyassimp 加载失败: {e}，尝试使用 Blender 脚本转换...")
            return self._load_fbx_via_blender(file_path)

    def _load_fbx_via_blender(self, file_path):
        """通过 Blender 命令行将 FBX 转换为 OBJ，然后加载"""
        import subprocess
        import tempfile

        # 创建临时 OBJ 文件路径
        temp_dir = tempfile.gettempdir()
        temp_obj = os.path.join(temp_dir, "temp_fbx_convert.obj")

        # Blender Python 脚本
        blender_script = f'''
import bpy
import sys

# 清空场景
bpy.ops.wm.read_factory_settings(use_empty=True)

# 导入 FBX
bpy.ops.import_scene.fbx(filepath=r"{file_path}")

# 导出为 OBJ
bpy.ops.wm.obj_export(filepath=r"{temp_obj}", export_materials=False)

# 退出
sys.exit(0)
'''

        # 创建临时脚本文件
        script_path = os.path.join(temp_dir, "fbx_convert_script.py")
        with open(script_path, 'w', encoding='utf-8') as f:
            f.write(blender_script)

        try:
            # 查找 Blender 可执行文件
            blender_paths = [
                r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe",
                r"C:\Program Files\Blender Foundation\Blender 4.1\blender.exe",
                r"C:\Program Files\Blender Foundation\Blender 4.0\blender.exe",
                r"C:\Program Files\Blender Foundation\Blender 3.6\blender.exe",
                r"C:\Program Files\Blender Foundation\Blender 3.5\blender.exe",
                "blender"  # 尝试从 PATH 中查找
            ]

            blender_exe = None
            for path in blender_paths:
                if os.path.exists(path) or path == "blender":
                    blender_exe = path
                    break

            if blender_exe is None:
                raise Exception("未找到 Blender，请安装 Blender 或 pyassimp 来支持 FBX 格式")

            self.log_message(f"使用 Blender 转换 FBX: {blender_exe}")

            # 运行 Blender
            result = subprocess.run(
                [blender_exe, "--background", "--python", script_path],
                capture_output=True,
                text=True,
                timeout=120
            )

            if result.returncode != 0:
                raise Exception(f"Blender 转换失败: {result.stderr}")

            if not os.path.exists(temp_obj):
                raise Exception("Blender 未能生成 OBJ 文件")

            # 加载生成的 OBJ 文件
            self.log_message("FBX 转换成功，正在加载...")
            scene = trimesh.load(temp_obj, force='scene')

            return scene

        finally:
            # 清理临时文件
            for temp_file in [script_path, temp_obj]:
                if os.path.exists(temp_file):
                    try:
                        os.remove(temp_file)
                    except:
                        pass
            # 清理 MTL 文件
            temp_mtl = temp_obj.replace('.obj', '.mtl')
            if os.path.exists(temp_mtl):
                try:
                    os.remove(temp_mtl)
                except:
                    pass

    # ========== 预设配置 ==========
    def apply_preset(self, preset_name):
        """应用预设配置"""
        if preset_name == "standard":
            self.export_textures_var.set(True)
            self.export_mtl_var.set(True)
            self.merge_vertices_var.set(True)
            self.process_normals_var.set(True)
            self.scale_var.set("1.0")
            self.log_message("已应用预设: 标准")
        elif preset_name == "high":
            self.export_textures_var.set(True)
            self.export_mtl_var.set(True)
            self.merge_vertices_var.set(True)
            self.process_normals_var.set(True)
            self.scale_var.set("1.0")
            self.log_message("已应用预设: 高质量")
        elif preset_name == "fast":
            self.export_textures_var.set(False)
            self.export_mtl_var.set(True)
            self.merge_vertices_var.set(False)
            self.process_normals_var.set(False)
            self.scale_var.set("1.0")
            self.log_message("已应用预设: 快速")

    # ========== 转换处理 ==========
    def start_conversion(self):
        """开始转换"""
        if not self.input_file or not os.path.exists(self.input_file):
            messagebox.showerror("错误", "输入文件不存在")
            return

        if not self.output_folder:
            messagebox.showerror("错误", "请选择输出文件夹")
            return

        self.log_message("=" * 60)
        self.log_message(f"开始转换: {os.path.basename(self.input_file)}")
        self.convert_btn.config(state=tk.DISABLED, text="转换中...")
        self.batch_btn.config(state=tk.DISABLED)

        # 在新线程中执行
        threading.Thread(
            target=self._conversion_thread,
            args=(self.input_file, self.output_folder),
            daemon=True
        ).start()

    def _conversion_thread(self, input_path, output_folder):
        """转换工作线程"""
        try:
            # 创建输出文件夹
            os.makedirs(output_folder, exist_ok=True)

            # 获取输出文件名
            output_name = self.output_name_var.get().strip()
            if not output_name:
                output_name = "model"

            output_obj = os.path.join(output_folder, f"{output_name}.obj")

            # 检查文件是否存在
            if os.path.exists(output_obj) and not self.overwrite_var.get():
                self.log_message(f"⚠ 文件已存在，跳过: {output_obj}")
                self.root.after(0, lambda: messagebox.showwarning(
                    "警告", f"文件已存在:\n{output_obj}\n\n请勾选'覆盖已存在的文件'或更改输出文件名"))
                return

            # 检测文件格式
            file_ext = os.path.splitext(input_path)[1].lower()
            format_name = self.SUPPORTED_FORMATS.get(file_ext, '未知')
            self.log_message(f"加载{format_name}文件: {os.path.basename(input_path)}")

            # 根据文件格式加载
            temp_glb_path = None
            scene = None

            if file_ext == '.fbx':
                # FBX 文件使用专门的加载方法
                scene = self._load_fbx_file(input_path)
            elif file_ext == '.gltf':
                # 检测文件实际格式（可能是GLB被错误命名为.gltf）
                is_actually_glb = False
                try:
                    with open(input_path, 'rb') as f:
                        magic = f.read(4)
                        if magic == b'glTF':
                            is_actually_glb = True
                            self.log_message("检测到文件实际是GLB格式（二进制），将按GLB处理")
                except Exception as e:
                    self.log_message(f"⚠ 检测文件格式失败: {e}")

                if is_actually_glb:
                    # 实际是GLB格式，直接按GLB加载
                    scene = trimesh.load(input_path, file_type='glb', force='scene')
                else:
                    # 真正的GLTF文件，先转换为GLB避免外部引用问题
                    self.log_message("检测到GLTF文件，正在转换为GLB...")
                    try:
                        import pygltflib
                        gltf = pygltflib.GLTF2().load(input_path)
                        temp_glb_path = input_path[:-5] + "_temp.glb"
                        gltf.save_binary(temp_glb_path)
                        input_path = temp_glb_path
                        self.log_message("GLTF转GLB成功")
                    except ImportError:
                        self.log_message("⚠ 未安装pygltflib，尝试直接加载GLTF（可能会失败）")
                    except Exception as e:
                        self.log_message(f"⚠ GLTF转GLB失败: {e}，尝试直接加载")

            # 如果还没有加载场景（GLB或GLTF）
            if scene is None:
                try:
                    scene = trimesh.load(input_path, force='scene')
                finally:
                    # 清理临时GLB文件
                    if temp_glb_path and os.path.exists(temp_glb_path):
                        try:
                            os.remove(temp_glb_path)
                            self.log_message("已清理临时GLB文件")
                        except:
                            pass

            self.log_message(f"文件加载成功")

            # 应用转换选项
            scale = float(self.scale_var.get())
            if scale != 1.0:
                self.log_message(f"应用缩放: {scale}")

            # 坐标系转换
            coord_system = self.coordinate_system_var.get()
            if coord_system != "keep":
                self.log_message(f"坐标系转换: {coord_system}")

            # 合并场景为单个mesh（如果需要）
            if isinstance(scene, trimesh.Scene):
                self.log_message(f"场景包含 {len(scene.geometry)} 个几何体")

                # 合并所有几何体
                meshes = []
                for name, geometry in scene.geometry.items():
                    if hasattr(geometry, 'vertices'):
                        # 应用缩放
                        if scale != 1.0:
                            geometry.apply_scale(scale)

                        # 坐标系转换
                        if coord_system == "y_up":
                            # Z-up to Y-up
                            geometry.apply_transform([
                                [1, 0, 0, 0],
                                [0, 0, 1, 0],
                                [0, -1, 0, 0],
                                [0, 0, 0, 1]
                            ])
                        elif coord_system == "z_up":
                            # Y-up to Z-up
                            geometry.apply_transform([
                                [1, 0, 0, 0],
                                [0, 0, -1, 0],
                                [0, 1, 0, 0],
                                [0, 0, 0, 1]
                            ])

                        meshes.append(geometry)

                if meshes:
                    combined_mesh = trimesh.util.concatenate(meshes)
                else:
                    raise Exception("场景中没有有效的几何体")
            else:
                combined_mesh = scene
                if scale != 1.0:
                    combined_mesh.apply_scale(scale)

            # 处理选项
            if self.merge_vertices_var.get():
                self.log_message("合并重复顶点...")
                combined_mesh.merge_vertices()

            # 导出OBJ
            self.log_message(f"导出OBJ文件: {output_name}.obj")

            # 准备导出参数
            export_kwargs = {
                'include_normals': self.process_normals_var.get(),
                'include_texture': self.export_textures_var.get()
            }

            # 导出
            combined_mesh.export(output_obj, file_type='obj', **export_kwargs)

            # 处理纹理
            if self.export_textures_var.get():
                self.log_message("处理纹理文件...")
                self._export_textures(scene if isinstance(scene, trimesh.Scene) else combined_mesh, output_folder)

            # 处理MTL文件
            if self.export_mtl_var.get():
                self.log_message("生成MTL材质文件...")
                self._generate_mtl(output_folder, output_name)

            self.log_message(f"✓ 转换成功!")
            self.log_message(f"  输出位置: {output_folder}")
            self.log_message(f"  OBJ文件: {output_name}.obj")

            self.root.after(0, lambda: messagebox.showinfo(
                "成功", f"转换完成!\n\n输出位置:\n{output_folder}"))

        except Exception as e:
            self.log_message(f"✗ 转换失败: {str(e)}")
            import traceback
            self.log_message(traceback.format_exc())
            self.root.after(0, lambda: messagebox.showerror("错误", f"转换失败:\n{str(e)}"))
        finally:
            self.root.after(0, lambda: self.convert_btn.config(state=tk.NORMAL, text="开始转换"))
            self.root.after(0, lambda: self.batch_btn.config(state=tk.NORMAL))

    def _export_textures(self, scene_or_mesh, output_folder):
        """导出纹理文件"""
        try:
            texture_folder = os.path.join(output_folder, "textures")
            os.makedirs(texture_folder, exist_ok=True)

            texture_count = 0

            if isinstance(scene_or_mesh, trimesh.Scene):
                for name, geometry in scene_or_mesh.geometry.items():
                    if hasattr(geometry, 'visual') and geometry.visual is not None:
                        texture_count += self._extract_texture_from_visual(
                            geometry.visual, texture_folder, texture_count)
            else:
                if hasattr(scene_or_mesh, 'visual') and scene_or_mesh.visual is not None:
                    texture_count = self._extract_texture_from_visual(
                        scene_or_mesh.visual, texture_folder, 0)

            if texture_count > 0:
                self.log_message(f"  导出了 {texture_count} 个纹理文件")
            else:
                self.log_message(f"  未找到纹理文件")

        except Exception as e:
            self.log_message(f"  ⚠ 纹理导出警告: {str(e)}")

    def _extract_texture_from_visual(self, visual, texture_folder, start_index):
        """从visual对象中提取纹理"""
        count = 0
        try:
            if hasattr(visual, 'material') and visual.material is not None:
                material = visual.material

                # 尝试获取图像
                if hasattr(material, 'image') and material.image is not None:
                    texture_path = os.path.join(texture_folder, f"texture_{start_index}.png")
                    material.image.save(texture_path)
                    count += 1

                # 尝试从baseColorTexture获取
                if hasattr(material, 'baseColorTexture') and material.baseColorTexture is not None:
                    texture_path = os.path.join(texture_folder, f"baseColor_{start_index}.png")
                    if isinstance(material.baseColorTexture, Image.Image):
                        material.baseColorTexture.save(texture_path)
                        count += 1

        except Exception as e:
            pass  # 静默处理单个纹理提取错误

        return count

    def _generate_mtl(self, output_folder, output_name):
        """生成MTL材质文件"""
        try:
            mtl_path = os.path.join(output_folder, f"{output_name}.mtl")

            # 检查是否有纹理文件
            texture_folder = os.path.join(output_folder, "textures")
            texture_files = []
            if os.path.exists(texture_folder):
                texture_files = [f for f in os.listdir(texture_folder)
                               if f.lower().endswith(('.png', '.jpg', '.jpeg'))]

            # 生成基本MTL文件
            with open(mtl_path, 'w', encoding='utf-8') as f:
                f.write(f"# Material file generated by 3D Model to OBJ Converter\n")
                f.write(f"# Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

                if texture_files:
                    for i, tex_file in enumerate(texture_files):
                        f.write(f"newmtl material_{i}\n")
                        f.write(f"Ka 1.0 1.0 1.0\n")
                        f.write(f"Kd 1.0 1.0 1.0\n")
                        f.write(f"Ks 0.0 0.0 0.0\n")
                        f.write(f"Ns 10.0\n")
                        f.write(f"map_Kd textures/{tex_file}\n\n")
                else:
                    f.write(f"newmtl default_material\n")
                    f.write(f"Ka 0.8 0.8 0.8\n")
                    f.write(f"Kd 0.8 0.8 0.8\n")
                    f.write(f"Ks 0.0 0.0 0.0\n")
                    f.write(f"Ns 10.0\n")

            self.log_message(f"  生成MTL文件: {output_name}.mtl")

        except Exception as e:
            self.log_message(f"  ⚠ MTL文件生成警告: {str(e)}")

    def batch_conversion(self):
        """批量转换文件夹"""
        folder = filedialog.askdirectory(title="选择包含3D模型文件的文件夹")
        if not folder:
            return

        # 查找所有支持的3D模型文件
        model_files = []
        for ext in ['*.glb', '*.gltf', '*.fbx']:
            import glob
            model_files.extend(glob.glob(os.path.join(folder, ext)))

        if not model_files:
            messagebox.showinfo("提示", "未找到支持的3D模型文件（GLB/GLTF/FBX）")
            return

        # 创建输出文件夹
        output_folder = os.path.join(folder, "converted_obj")
        os.makedirs(output_folder, exist_ok=True)

        self.log_message("=" * 60)
        self.log_message(f"批量转换开始，共 {len(model_files)} 个文件")
        self.log_message(f"输出文件夹: {output_folder}")

        self.batch_btn.config(state=tk.DISABLED, text="批量转换中...")
        self.convert_btn.config(state=tk.DISABLED)

        # 在新线程中执行
        threading.Thread(
            target=self._batch_conversion_thread,
            args=(model_files, output_folder),
            daemon=True
        ).start()

    def _batch_conversion_thread(self, model_files, output_folder):
        """批量转换工作线程"""
        success_count = 0
        failed_count = 0

        for i, model_file in enumerate(model_files, 1):
            base_name = os.path.splitext(os.path.basename(model_file))[0]
            file_output_folder = os.path.join(output_folder, base_name)
            file_ext = os.path.splitext(model_file)[1].lower()
            format_name = self.SUPPORTED_FORMATS.get(file_ext, '未知')

            self.log_message(f"\n[{i}/{len(model_files)}] 处理: {os.path.basename(model_file)} ({format_name})")

            try:
                # 创建单独的输出文件夹
                os.makedirs(file_output_folder, exist_ok=True)

                # 根据文件格式加载
                if file_ext == '.fbx':
                    scene = self._load_fbx_file(model_file)
                else:
                    scene = trimesh.load(model_file, force='scene')

                # 获取缩放
                scale = float(self.scale_var.get())

                # 处理场景
                if isinstance(scene, trimesh.Scene):
                    meshes = []
                    for name, geometry in scene.geometry.items():
                        if hasattr(geometry, 'vertices'):
                            if scale != 1.0:
                                geometry.apply_scale(scale)
                            meshes.append(geometry)

                    if meshes:
                        combined_mesh = trimesh.util.concatenate(meshes)
                    else:
                        raise Exception("没有有效的几何体")
                else:
                    combined_mesh = scene
                    if scale != 1.0:
                        combined_mesh.apply_scale(scale)

                # 合并顶点
                if self.merge_vertices_var.get():
                    combined_mesh.merge_vertices()

                # 导出
                output_obj = os.path.join(file_output_folder, f"{base_name}.obj")
                combined_mesh.export(output_obj, file_type='obj',
                                   include_normals=self.process_normals_var.get())

                # 导出纹理
                if self.export_textures_var.get():
                    self._export_textures(scene if isinstance(scene, trimesh.Scene) else combined_mesh,
                                        file_output_folder)

                # 生成MTL
                if self.export_mtl_var.get():
                    self._generate_mtl(file_output_folder, base_name)

                self.log_message(f"  ✓ 成功")
                success_count += 1

            except Exception as e:
                self.log_message(f"  ✗ 失败: {str(e)}")
                failed_count += 1

        self.log_message("\n" + "=" * 60)
        self.log_message(f"批量转换完成！")
        self.log_message(f"成功: {success_count} / 失败: {failed_count} / 总计: {len(model_files)}")
        self.log_message(f"输出位置: {output_folder}")

        self.root.after(0, lambda: self.batch_btn.config(state=tk.NORMAL, text="批量转换文件夹"))
        self.root.after(0, lambda: self.convert_btn.config(state=tk.NORMAL))
        self.root.after(0, lambda: messagebox.showinfo(
            "完成",
            f"批量转换完成！\n\n成功: {success_count}\n失败: {failed_count}\n总计: {len(model_files)}\n\n输出文件夹: {output_folder}"
        ))

    # ========== 日志管理 ==========
    def log_message(self, message):
        """添加日志消息"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}\n"
        self.log_text.insert(tk.END, log_entry)
        self.log_text.see(tk.END)

    def clear_log(self):
        """清空日志"""
        self.log_text.delete(1.0, tk.END)

    def save_log(self):
        """保存日志"""
        log_content = self.log_text.get(1.0, tk.END)
        if not log_content.strip():
            messagebox.showinfo("提示", "日志为空")
            return

        file_path = filedialog.asksaveasfilename(
            title="保存日志",
            defaultextension=".txt",
            filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")]
        )

        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(log_content)
                messagebox.showinfo("成功", f"日志已保存到:\n{file_path}")
            except Exception as e:
                messagebox.showerror("错误", f"保存日志失败:\n{str(e)}")


def main():
    """主程序入口"""
    # 解析命令行参数
    parser = argparse.ArgumentParser(description='3D Model to OBJ Converter (支持 GLB/GLTF/FBX)')
    parser.add_argument('--file', type=str, help='指定要转换的3D模型文件路径（支持GLB/GLTF/FBX）')
    parser.add_argument('--auto', action='store_true', help='自动开始转换（需配合 --file 使用）')
    args = parser.parse_args()

    root = tk.Tk()

    # 如果提供了文件参数，传递给应用
    if args.file:
        app = ModelConvertOBJApp(root, input_file=args.file, auto_convert=args.auto)
    else:
        app = ModelConvertOBJApp(root)

    root.mainloop()


# 保持向后兼容的别名
GLBConvertOBJApp = ModelConvertOBJApp


if __name__ == "__main__":
    main()
