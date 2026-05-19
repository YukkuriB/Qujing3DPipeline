#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Auto Baker 自动烘焙工具
基于sbsbaker的自动烘焙工具
"""

import os
import sys
import subprocess
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import json
from pathlib import Path
from PIL import Image, ImageTk


class AutoBakerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("曲径 - 烘焙")
        self.root.geometry("900x867")  # 高度+67px适应header

        # 设置窗口图标
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Assets", "QujingIcon.png")
        if os.path.exists(icon_path):
            icon_image = Image.open(icon_path)
            icon_photo = ImageTk.PhotoImage(icon_image)
            self.root.iconphoto(True, icon_photo)
            self._icon_photo = icon_photo  # 保持引用防止垃圾回收

        # 配置文件路径
        self.config_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "autobaker_config.json")

        # Variables
        self.work_directory = None
        self.low_poly_path = tk.StringVar()
        self.high_poly_path = tk.StringVar()
        self.output_path = tk.StringVar(value=os.getcwd())
        self.output_name = tk.StringVar(value="{inputName}_{bakerName}")

        # Resolution
        self.resolution_width = tk.IntVar(value=10)  # 2^10 = 1024
        self.resolution_height = tk.IntVar(value=10)  # 2^10 = 1024

        # Format
        self.output_format = tk.StringVar(value="png")

        # Normal format
        self.normal_format = tk.IntVar(value=1)  # 0=OpenGL, 1=DirectX

        # Other options
        self.antialiasing = tk.IntVar(value=2)  # 0=None, 1=2x2, 2=4x4, 3=8x8
        self.dilation_width = tk.IntVar(value=4)
        self.apply_diffusion = tk.BooleanVar(value=True)
        self.average_normals = tk.BooleanVar(value=True)
        self.ignore_backface = tk.BooleanVar(value=True)
        self.relative_to_bbox = tk.BooleanVar(value=True)
        self.max_frontal = tk.DoubleVar(value=0.01)
        self.max_rear = tk.DoubleVar(value=0.01)
        self.disable_gpu = tk.BooleanVar(value=False)

        # Bake types
        self.bake_types = {
            'normal-from-mesh': tk.BooleanVar(value=True),
            'ambient-occlusion-from-mesh': tk.BooleanVar(value=False),
            'curvature-from-mesh': tk.BooleanVar(value=False),
            'height-from-mesh': tk.BooleanVar(value=False),
            'position-from-mesh': tk.BooleanVar(value=False),
            'thickness-from-mesh': tk.BooleanVar(value=False),
            'color-from-mesh': tk.BooleanVar(value=False),
            'bent-normal-from-mesh': tk.BooleanVar(value=False),
        }

        # sbsbaker executable path
        self.sbsbaker_path = tk.StringVar(value="sbsbaker")

        # 加载保存的配置
        self.load_auto_config()

        self.create_widgets()

        # 绑定窗口关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def create_widgets(self):
        # Header栏 - 67px高，白底，贯通左右
        header_frame = tk.Frame(self.root, height=67, bg='white')
        header_frame.pack(fill=tk.X, side=tk.TOP)
        header_frame.pack_propagate(False)

        # 左侧：职能文字标签
        func_label = tk.Label(header_frame, text="自动烘焙",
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

        # Create notebook for tabs
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill='both', expand=True, padx=5, pady=5)

        # 标签页 1: 主要设置
        main_frame = ttk.Frame(notebook)
        notebook.add(main_frame, text='主要设置')
        self.create_main_settings(main_frame)

        # 标签页 2: 烘焙选项
        bake_frame = ttk.Frame(notebook)
        notebook.add(bake_frame, text='烘焙类型')
        self.create_bake_options(bake_frame)

        # 标签页 3: 高级设置
        advanced_frame = ttk.Frame(notebook)
        notebook.add(advanced_frame, text='高级设置')
        self.create_advanced_settings(advanced_frame)

        # 标签页 4: 日志输出
        log_frame = ttk.Frame(notebook)
        notebook.add(log_frame, text='日志')
        self.create_log_output(log_frame)

        # Bottom buttons
        button_frame = ttk.Frame(self.root)
        button_frame.pack(fill='x', padx=5, pady=5)

        ttk.Button(button_frame, text="开始烘焙", command=self.start_baking,
                  style='Accent.TButton').pack(side='right', padx=5)
        ttk.Button(button_frame, text="保存预设", command=self.save_preset).pack(side='right', padx=5)
        ttk.Button(button_frame, text="加载预设", command=self.load_preset).pack(side='right', padx=5)

        # 添加自动保存的监听
        self.setup_auto_save_listeners()

    def create_main_settings(self, parent):
        # 工作目录部分
        workdir_frame = ttk.LabelFrame(parent, text="工作目录", padding=10)
        workdir_frame.pack(fill='x', padx=10, pady=5)

        ttk.Label(workdir_frame, text="工作目录:").grid(row=0, column=0, sticky='w', pady=5)
        self.workdir_entry = ttk.Entry(workdir_frame, width=50)
        self.workdir_entry.grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(workdir_frame, text="粘贴", command=self.paste_workdir).grid(row=0, column=2, padx=2)
        ttk.Button(workdir_frame, text="浏览", command=self.browse_workdir).grid(row=0, column=3, padx=2)

        # 文件信息显示
        self.workdir_info_label = ttk.Label(workdir_frame, text="未选择工作目录", foreground="gray")
        self.workdir_info_label.grid(row=1, column=0, columnspan=4, sticky='w', pady=5)

        # 输入模型部分
        mesh_frame = ttk.LabelFrame(parent, text="模型文件", padding=10)
        mesh_frame.pack(fill='x', padx=10, pady=5)

        # 低模
        ttk.Label(mesh_frame, text="低模网格:").grid(row=0, column=0, sticky='w', pady=5)
        ttk.Entry(mesh_frame, textvariable=self.low_poly_path, width=50).grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(mesh_frame, text="浏览...", command=self.browse_low_poly).grid(row=0, column=2, padx=5)

        # 高模
        ttk.Label(mesh_frame, text="高模网格:").grid(row=1, column=0, sticky='w', pady=5)
        ttk.Entry(mesh_frame, textvariable=self.high_poly_path, width=50).grid(row=1, column=1, padx=5, pady=5)
        ttk.Button(mesh_frame, text="浏览...", command=self.browse_high_poly).grid(row=1, column=2, padx=5)

        # 输出设置部分
        output_frame = ttk.LabelFrame(parent, text="输出设置", padding=10)
        output_frame.pack(fill='x', padx=10, pady=5)

        # 输出路径
        ttk.Label(output_frame, text="输出路径:").grid(row=0, column=0, sticky='w', pady=5)
        ttk.Entry(output_frame, textvariable=self.output_path, width=50).grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(output_frame, text="浏览...", command=self.browse_output_path).grid(row=0, column=2, padx=5)

        # 输出名称模式
        ttk.Label(output_frame, text="输出名称:").grid(row=1, column=0, sticky='w', pady=5)
        ttk.Entry(output_frame, textvariable=self.output_name, width=50).grid(row=1, column=1, padx=5, pady=5)
        ttk.Label(output_frame, text="可用变量: {bakerName} (会自动替换为贴图类型名称)",
                 font=('Arial', 8)).grid(row=2, column=1, sticky='w')

        # 分辨率部分
        res_frame = ttk.LabelFrame(parent, text="分辨率 (2^N)", padding=10)
        res_frame.pack(fill='x', padx=10, pady=5)

        ttk.Label(res_frame, text="宽度 (2^N):").grid(row=0, column=0, sticky='w', pady=5)
        width_spin = ttk.Spinbox(res_frame, from_=6, to=14, textvariable=self.resolution_width, width=10)
        width_spin.grid(row=0, column=1, padx=5, pady=5, sticky='w')
        width_label = ttk.Label(res_frame, text="")
        width_label.grid(row=0, column=2, padx=5)

        ttk.Label(res_frame, text="高度 (2^N):").grid(row=1, column=0, sticky='w', pady=5)
        height_spin = ttk.Spinbox(res_frame, from_=6, to=14, textvariable=self.resolution_height, width=10)
        height_spin.grid(row=1, column=1, padx=5, pady=5, sticky='w')
        height_label = ttk.Label(res_frame, text="")
        height_label.grid(row=1, column=2, padx=5)

        # Update resolution labels
        def update_res_labels(*args):
            width_label.config(text=f"= {2**self.resolution_width.get()}px")
            height_label.config(text=f"= {2**self.resolution_height.get()}px")

        self.resolution_width.trace('w', update_res_labels)
        self.resolution_height.trace('w', update_res_labels)
        update_res_labels()

        # Quick resolution buttons
        quick_res_frame = ttk.Frame(res_frame)
        quick_res_frame.grid(row=2, column=0, columnspan=3, pady=5)

        for size, exp in [("512", 9), ("1024", 10), ("2048", 11), ("4096", 12)]:
            ttk.Button(quick_res_frame, text=size,
                      command=lambda e=exp: self.set_resolution(e, e)).pack(side='left', padx=2)

        # 格式部分
        format_frame = ttk.LabelFrame(parent, text="输出格式", padding=10)
        format_frame.pack(fill='x', padx=10, pady=5)

        formats = ['png', 'tga', 'tiff', 'exr', 'jpg', 'bmp', 'psd']
        ttk.Label(format_frame, text="格式:").pack(side='left', padx=5)
        format_combo = ttk.Combobox(format_frame, textvariable=self.output_format,
                                    values=formats, width=15, state='readonly')
        format_combo.pack(side='left', padx=5)

        ttk.Label(format_frame, text="法线格式:").pack(side='left', padx=20)
        ttk.Radiobutton(format_frame, text="OpenGL", variable=self.normal_format,
                       value=0).pack(side='left', padx=5)
        ttk.Radiobutton(format_frame, text="DirectX", variable=self.normal_format,
                       value=1).pack(side='left', padx=5)

    def create_bake_options(self, parent):
        bake_frame = ttk.LabelFrame(parent, text="选择烘焙类型", padding=10)
        bake_frame.pack(fill='both', expand=True, padx=10, pady=5)

        bake_descriptions = {
            'normal-from-mesh': '法线贴图 - 从高模烘焙法线到低模',
            'ambient-occlusion-from-mesh': '环境光遮蔽 - 从高模烘焙AO',
            'curvature-from-mesh': '曲率贴图 - 烘焙表面曲率信息',
            'height-from-mesh': '高度贴图 - 烘焙高度/置换信息',
            'position-from-mesh': '位置贴图 - 烘焙世界/物体空间位置',
            'thickness-from-mesh': '厚度贴图 - 烘焙网格厚度信息',
            'color-from-mesh': '颜色贴图 - 烘焙顶点/材质颜色',
            'bent-normal-from-mesh': '弯曲法线 - 烘焙弯曲法线以获得更好的AO',
        }

        row = 0
        for bake_type, var in self.bake_types.items():
            cb = ttk.Checkbutton(bake_frame, text=bake_type, variable=var)
            cb.grid(row=row, column=0, sticky='w', pady=3, padx=5)

            desc = bake_descriptions.get(bake_type, '')
            ttk.Label(bake_frame, text=desc, font=('Arial', 9)).grid(row=row, column=1,
                                                                     sticky='w', padx=10)
            row += 1

        # 全选/取消全选按钮
        button_frame = ttk.Frame(bake_frame)
        button_frame.grid(row=row, column=0, columnspan=2, pady=10)
        ttk.Button(button_frame, text="全选", command=self.select_all_bakes).pack(side='left', padx=5)
        ttk.Button(button_frame, text="取消全选", command=self.deselect_all_bakes).pack(side='left', padx=5)

    def create_advanced_settings(self, parent):
        # sbsbaker 路径
        path_frame = ttk.LabelFrame(parent, text="sbsbaker 可执行文件", padding=10)
        path_frame.pack(fill='x', padx=10, pady=5)

        ttk.Label(path_frame, text="路径:").pack(side='left', padx=5)
        ttk.Entry(path_frame, textvariable=self.sbsbaker_path, width=40).pack(side='left', padx=5)
        ttk.Button(path_frame, text="浏览...", command=self.browse_sbsbaker).pack(side='left', padx=5)

        # 光线追踪选项
        ray_frame = ttk.LabelFrame(parent, text="光线追踪", padding=10)
        ray_frame.pack(fill='x', padx=10, pady=5)

        ttk.Label(ray_frame, text="最大正向距离:").grid(row=0, column=0, sticky='w', pady=5)
        ttk.Spinbox(ray_frame, from_=0.001, to=1.0, increment=0.001,
                   textvariable=self.max_frontal, width=15).grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(ray_frame, text="最大反向距离:").grid(row=1, column=0, sticky='w', pady=5)
        ttk.Spinbox(ray_frame, from_=0.001, to=1.0, increment=0.001,
                   textvariable=self.max_rear, width=15).grid(row=1, column=1, padx=5, pady=5)

        ttk.Checkbutton(ray_frame, text="相对于包围盒",
                       variable=self.relative_to_bbox).grid(row=2, column=0, columnspan=2, sticky='w', pady=5)
        ttk.Checkbutton(ray_frame, text="忽略背面",
                       variable=self.ignore_backface).grid(row=3, column=0, columnspan=2, sticky='w', pady=5)
        ttk.Checkbutton(ray_frame, text="平均法线",
                       variable=self.average_normals).grid(row=4, column=0, columnspan=2, sticky='w', pady=5)

        # GPU 选项
        gpu_frame = ttk.LabelFrame(parent, text="GPU 设置", padding=10)
        gpu_frame.pack(fill='x', padx=10, pady=5)

        ttk.Checkbutton(gpu_frame, text="禁用 GPU 加速（如果遇到崩溃问题可尝试启用）",
                       variable=self.disable_gpu).pack(anchor='w', pady=5)

        # 后处理选项
        post_frame = ttk.LabelFrame(parent, text="后处理", padding=10)
        post_frame.pack(fill='x', padx=10, pady=5)

        ttk.Label(post_frame, text="抗锯齿:").grid(row=0, column=0, sticky='w', pady=5)
        aa_options = ['None', '2x2 Subsampling', '4x4 Subsampling', '8x8 Subsampling']
        ttk.Combobox(post_frame, textvariable=self.antialiasing, values=list(range(4)),
                    width=20, state='readonly').grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(post_frame, text="扩张宽度:").grid(row=1, column=0, sticky='w', pady=5)
        ttk.Spinbox(post_frame, from_=1, to=32, textvariable=self.dilation_width,
                   width=15).grid(row=1, column=1, padx=5, pady=5)

        ttk.Checkbutton(post_frame, text="应用扩散",
                       variable=self.apply_diffusion).grid(row=2, column=0, columnspan=2, sticky='w', pady=5)

    def create_log_output(self, parent):
        log_frame = ttk.Frame(parent)
        log_frame.pack(fill='both', expand=True, padx=5, pady=5)

        self.log_text = scrolledtext.ScrolledText(log_frame, wrap=tk.WORD, height=20)
        self.log_text.pack(fill='both', expand=True)

        button_frame = ttk.Frame(log_frame)
        button_frame.pack(fill='x', pady=5)
        ttk.Button(button_frame, text="清除日志", command=self.clear_log).pack(side='right')

    def setup_auto_save_listeners(self):
        """设置自动保存监听器"""
        # 延迟保存，避免频繁写入
        def delayed_save(*args):
            if hasattr(self, '_save_timer'):
                self.root.after_cancel(self._save_timer)
            self._save_timer = self.root.after(500, self.save_auto_config)  # 500ms后保存

        # 监听所有设置变量
        self.output_name.trace('w', delayed_save)
        self.resolution_width.trace('w', delayed_save)
        self.resolution_height.trace('w', delayed_save)
        self.output_format.trace('w', delayed_save)
        self.normal_format.trace('w', delayed_save)
        self.antialiasing.trace('w', delayed_save)
        self.dilation_width.trace('w', delayed_save)
        self.apply_diffusion.trace('w', delayed_save)
        self.average_normals.trace('w', delayed_save)
        self.ignore_backface.trace('w', delayed_save)
        self.relative_to_bbox.trace('w', delayed_save)
        self.max_frontal.trace('w', delayed_save)
        self.max_rear.trace('w', delayed_save)
        self.disable_gpu.trace('w', delayed_save)
        self.sbsbaker_path.trace('w', delayed_save)

        # 监听烘焙类型
        for var in self.bake_types.values():
            var.trace('w', delayed_save)

    def browse_low_poly(self):
        filename = filedialog.askopenfilename(
            title="选择低模网格",
            filetypes=[("3D文件", "*.fbx *.obj *.dae *.gltf *.glb"), ("所有文件", "*.*")]
        )
        if filename:
            self.low_poly_path.set(filename)

    def browse_high_poly(self):
        filename = filedialog.askopenfilename(
            title="选择高模网格",
            filetypes=[("3D文件", "*.fbx *.obj *.dae *.gltf *.glb"), ("所有文件", "*.*")]
        )
        if filename:
            self.high_poly_path.set(filename)

    def browse_output_path(self):
        directory = filedialog.askdirectory(title="选择输出目录")
        if directory:
            self.output_path.set(directory)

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
        directory = filedialog.askdirectory(title="选择工作目录")
        if directory:
            self.set_workdir(directory)

    def select_file_from_list(self, files, title="选择文件"):
        """当找到多个文件时弹出选择对话框"""
        if not files:
            return None

        if len(files) == 1:
            return files[0]

        # 创建选择对话框
        dialog = tk.Toplevel(self.root)
        dialog.title(title)
        dialog.geometry("500x300")
        dialog.transient(self.root)
        dialog.grab_set()

        selected_file = tk.StringVar()

        ttk.Label(dialog, text=f"找到 {len(files)} 个文件，请选择一个：",
                 font=('Arial', 10, 'bold')).pack(pady=10)

        # 创建列表框
        listbox_frame = ttk.Frame(dialog)
        listbox_frame.pack(fill='both', expand=True, padx=10, pady=5)

        scrollbar = ttk.Scrollbar(listbox_frame)
        scrollbar.pack(side='right', fill='y')

        listbox = tk.Listbox(listbox_frame, yscrollcommand=scrollbar.set,
                            font=('Arial', 9))
        listbox.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=listbox.yview)

        for file in files:
            listbox.insert(tk.END, file)

        listbox.select_set(0)

        def on_confirm():
            selection = listbox.curselection()
            if selection:
                selected_file.set(files[selection[0]])
                dialog.destroy()

        def on_double_click(event):
            on_confirm()

        listbox.bind('<Double-Button-1>', on_double_click)

        # 按钮
        button_frame = ttk.Frame(dialog)
        button_frame.pack(fill='x', padx=10, pady=10)

        ttk.Button(button_frame, text="确定", command=on_confirm).pack(side='right', padx=5)
        ttk.Button(button_frame, text="取消",
                  command=dialog.destroy).pack(side='right', padx=5)

        dialog.wait_window()
        return selected_file.get() if selected_file.get() else None

    def set_workdir(self, workdir):
        """设置工作目录并自动查找高模和低模文件"""
        self.work_directory = workdir
        self.workdir_entry.delete(0, tk.END)
        self.workdir_entry.insert(0, workdir)

        self.log(f"已设置工作目录: {workdir}")

        # 查找 02_HighPoly 文件夹
        highpoly_folder = os.path.join(workdir, "02_HighPoly")
        uv_folder = os.path.join(workdir, "04_UV")
        lowpoly_folder = os.path.join(workdir, "03_LowPoly")

        highpoly_found = os.path.exists(highpoly_folder)
        uv_found = os.path.exists(uv_folder)
        lowpoly_found = os.path.exists(lowpoly_folder)

        if not highpoly_found and not uv_found and not lowpoly_found:
            self.workdir_info_label.config(
                text="✗ 未找到 02_HighPoly、04_UV 或 03_LowPoly 文件夹",
                foreground="red"
            )
            self.log("警告: 未找到 02_HighPoly、04_UV 或 03_LowPoly 文件夹")
            return

        highpoly_objs = []
        lowpoly_objs = []

        # 查找高模OBJ文件
        if highpoly_found:
            highpoly_objs = [f for f in os.listdir(highpoly_folder)
                            if f.lower().endswith('.obj')]

            if highpoly_objs:
                selected_high = self.select_file_from_list(highpoly_objs,
                                                          "选择高模文件")
                if selected_high:
                    highpoly_file = os.path.join(highpoly_folder, selected_high)
                    self.high_poly_path.set(highpoly_file)
                    self.log(f"✓ 高模文件: {selected_high}")
            else:
                self.log("警告: 02_HighPoly 文件夹中未找到OBJ文件")

        # 查找低模OBJ文件，优先从04_UV文件夹查找
        lowpoly_source = None
        if uv_found:
            lowpoly_objs = [f for f in os.listdir(uv_folder)
                           if f.lower().endswith('.obj')]
            if lowpoly_objs:
                lowpoly_source = uv_folder
                self.log(f"在 04_UV 文件夹中找到 {len(lowpoly_objs)} 个OBJ文件")

        # 如果04_UV中没有找到，尝试03_LowPoly
        if not lowpoly_objs and lowpoly_found:
            lowpoly_objs = [f for f in os.listdir(lowpoly_folder)
                           if f.lower().endswith('.obj')]
            if lowpoly_objs:
                lowpoly_source = lowpoly_folder
                self.log(f"在 03_LowPoly 文件夹中找到 {len(lowpoly_objs)} 个OBJ文件")

        if lowpoly_objs and lowpoly_source:
            selected_low = self.select_file_from_list(lowpoly_objs,
                                                     "选择低模文件")
            if selected_low:
                lowpoly_file = os.path.join(lowpoly_source, selected_low)
                self.low_poly_path.set(lowpoly_file)
                folder_name = os.path.basename(lowpoly_source)
                self.log(f"✓ 低模文件 (来自 {folder_name}): {selected_low}")
        else:
            self.log("警告: 04_UV 和 03_LowPoly 文件夹中均未找到OBJ文件")

        # 设置输出路径（默认到工作目录下的05_Tex文件夹）
        output_folder = os.path.join(workdir, "05_Tex")
        self.output_path.set(output_folder)
        self.log(f"✓ 输出路径: 05_Tex")

        # 设置输出文件名（使用工作目录名作为前缀）
        workdir_name = os.path.basename(workdir)
        output_name_template = f"{workdir_name}_{{bakerName}}"
        self.output_name.set(output_name_template)
        self.log(f"✓ 输出文件名模板: {output_name_template}")
        self.log(f"  (贴图类型会自动简化，如: {workdir_name}_N, {workdir_name}_AO 等)")

        # 更新状态标签
        status_parts = []
        if highpoly_found and highpoly_objs:
            status_parts.append(f"高模: {len(highpoly_objs)}个")
        if lowpoly_objs and lowpoly_source:
            folder_name = os.path.basename(lowpoly_source)
            status_parts.append(f"低模 ({folder_name}): {len(lowpoly_objs)}个")

        if status_parts:
            self.workdir_info_label.config(
                text=f"✓ 已找到 {', '.join(status_parts)}",
                foreground="green"
            )
        else:
            self.workdir_info_label.config(
                text="✗ 未找到有效的OBJ文件",
                foreground="orange"
            )

    def browse_sbsbaker(self):
        filename = filedialog.askopenfilename(
            title="选择sbsbaker可执行文件",
            filetypes=[("可执行文件", "*.exe"), ("所有文件", "*.*")]
        )
        if filename:
            self.sbsbaker_path.set(filename)
            self.save_auto_config()  # 自动保存配置

    def set_resolution(self, width, height):
        self.resolution_width.set(width)
        self.resolution_height.set(height)
        self.save_auto_config()

    def select_all_bakes(self):
        for var in self.bake_types.values():
            var.set(True)
        self.save_auto_config()

    def deselect_all_bakes(self):
        for var in self.bake_types.values():
            var.set(False)
        self.save_auto_config()

    def log(self, message):
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)
        self.root.update()

    def clear_log(self):
        self.log_text.delete(1.0, tk.END)

    def save_preset(self):
        filename = filedialog.asksaveasfilename(
            title="保存预设",
            defaultextension=".json",
            filetypes=[("JSON文件", "*.json"), ("所有文件", "*.*")]
        )
        if filename:
            preset = {
                'low_poly_path': self.low_poly_path.get(),
                'high_poly_path': self.high_poly_path.get(),
                'output_path': self.output_path.get(),
                'output_name': self.output_name.get(),
                'resolution_width': self.resolution_width.get(),
                'resolution_height': self.resolution_height.get(),
                'output_format': self.output_format.get(),
                'normal_format': self.normal_format.get(),
                'antialiasing': self.antialiasing.get(),
                'dilation_width': self.dilation_width.get(),
                'apply_diffusion': self.apply_diffusion.get(),
                'average_normals': self.average_normals.get(),
                'ignore_backface': self.ignore_backface.get(),
                'relative_to_bbox': self.relative_to_bbox.get(),
                'max_frontal': self.max_frontal.get(),
                'max_rear': self.max_rear.get(),
                'disable_gpu': self.disable_gpu.get(),
                'bake_types': {k: v.get() for k, v in self.bake_types.items()},
                'sbsbaker_path': self.sbsbaker_path.get(),
            }
            with open(filename, 'w') as f:
                json.dump(preset, f, indent=4)
            self.log(f"预设已保存到: {filename}")

    def load_preset(self):
        filename = filedialog.askopenfilename(
            title="加载预设",
            filetypes=[("JSON文件", "*.json"), ("所有文件", "*.*")]
        )
        if filename:
            try:
                with open(filename, 'r') as f:
                    preset = json.load(f)

                self.low_poly_path.set(preset.get('low_poly_path', ''))
                self.high_poly_path.set(preset.get('high_poly_path', ''))
                self.output_path.set(preset.get('output_path', ''))
                self.output_name.set(preset.get('output_name', ''))
                self.resolution_width.set(preset.get('resolution_width', 10))
                self.resolution_height.set(preset.get('resolution_height', 10))
                self.output_format.set(preset.get('output_format', 'png'))
                self.normal_format.set(preset.get('normal_format', 1))
                self.antialiasing.set(preset.get('antialiasing', 2))
                self.dilation_width.set(preset.get('dilation_width', 4))
                self.apply_diffusion.set(preset.get('apply_diffusion', True))
                self.average_normals.set(preset.get('average_normals', True))
                self.ignore_backface.set(preset.get('ignore_backface', True))
                self.relative_to_bbox.set(preset.get('relative_to_bbox', True))
                self.max_frontal.set(preset.get('max_frontal', 0.01))
                self.max_rear.set(preset.get('max_rear', 0.01))
                self.disable_gpu.set(preset.get('disable_gpu', False))

                bake_types = preset.get('bake_types', {})
                for k, v in bake_types.items():
                    if k in self.bake_types:
                        self.bake_types[k].set(v)

                self.sbsbaker_path.set(preset.get('sbsbaker_path', 'sbsbaker'))

                self.log(f"预设已从以下位置加载: {filename}")
            except Exception as e:
                messagebox.showerror("错误", f"加载预设失败: {str(e)}")

    def build_command(self, bake_type):
        """为给定的烘焙类型构建sbsbaker命令"""
        cmd = [self.sbsbaker_path.get(), '--verbose', bake_type]

        # 贴图类型缩写映射
        bake_type_short_names = {
            'normal-from-mesh': 'N',
            'ambient-occlusion-from-mesh': 'AO',
            'curvature-from-mesh': 'C',
            'height-from-mesh': 'H',
            'position-from-mesh': 'P',
            'thickness-from-mesh': 'T',
            'color-from-mesh': 'Col',
            'bent-normal-from-mesh': 'BN',
        }

        # GPU 设置
        if self.disable_gpu.get():
            cmd.extend(['--disable-gpu', 'yes'])

        # 输入网格
        low_poly = self.low_poly_path.get()
        if not low_poly:
            raise ValueError("未指定低模网格")
        cmd.append(low_poly)

        # High poly mesh
        high_poly = self.high_poly_path.get()
        if high_poly:
            cmd.extend(['--highdef-mesh', high_poly])

        # Output settings
        cmd.extend(['--output-path', self.output_path.get()])

        # 替换输出名称中的{bakerName}为简短名称
        output_name = self.output_name.get()
        short_name = bake_type_short_names.get(bake_type, bake_type)
        output_name = output_name.replace('{bakerName}', short_name)
        cmd.extend(['--output-name', output_name])

        cmd.extend(['--output-format', self.output_format.get()])

        # Resolution
        res = f"{self.resolution_width.get()},{self.resolution_height.get()}"
        cmd.extend(['--output-size', res])

        # Normal format (for relevant bake types)
        if 'normal' in bake_type or 'bent' in bake_type:
            cmd.extend(['--normal-format', str(self.normal_format.get())])

        # Common options
        cmd.extend(['--antialiasing', str(self.antialiasing.get())])
        cmd.extend(['--dilation-width', str(self.dilation_width.get())])
        cmd.extend(['--apply-diffusion', str(self.apply_diffusion.get()).lower()])
        cmd.extend(['--average-normals', str(self.average_normals.get()).lower()])
        cmd.extend(['--ignore-backface', str(self.ignore_backface.get()).lower()])
        cmd.extend(['--relative-to-bbox', str(self.relative_to_bbox.get()).lower()])
        cmd.extend(['--max-frontal', str(self.max_frontal.get())])
        cmd.extend(['--max-rear', str(self.max_rear.get())])

        return cmd

    def run_baking(self):
        """运行烘焙过程"""
        try:
            # 验证输入
            if not self.low_poly_path.get():
                raise ValueError("请选择低模网格")

            if not os.path.exists(self.low_poly_path.get()):
                raise ValueError("低模网格文件不存在")

            if self.high_poly_path.get() and not os.path.exists(self.high_poly_path.get()):
                raise ValueError("高模网格文件不存在")

            # 获取选中的烘焙类型
            selected_bakes = [k for k, v in self.bake_types.items() if v.get()]

            if not selected_bakes:
                raise ValueError("请至少选择一个烘焙类型")

            self.log("="*60)
            self.log("开始烘焙过程...")
            self.log(f"低模: {self.low_poly_path.get()}")
            self.log(f"高模: {self.high_poly_path.get()}")
            self.log(f"输出路径: {self.output_path.get()}")
            self.log(f"分辨率: {2**self.resolution_width.get()}x{2**self.resolution_height.get()}")
            self.log(f"选中的烘焙类型: {', '.join(selected_bakes)}")
            self.log("="*60)

            # 确保输出目录存在
            output_dir = self.output_path.get()
            if not os.path.exists(output_dir):
                os.makedirs(output_dir)
                self.log(f"已创建输出目录: {output_dir}")

            # 运行每个烘焙类型
            for bake_type in selected_bakes:
                self.log(f"\n>>> 正在烘焙: {bake_type}")

                try:
                    cmd = self.build_command(bake_type)
                    self.log(f"命令: {' '.join(cmd)}")

                    # 运行命令
                    process = subprocess.Popen(
                        cmd,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        universal_newlines=True,
                        encoding='utf-8',
                        errors='replace'
                    )

                    # 读取输出
                    for line in process.stdout:
                        self.log(line.rstrip())

                    process.wait()

                    if process.returncode == 0:
                        self.log(f"[完成] {bake_type} 成功完成")
                    else:
                        self.log(f"[失败] {bake_type} 失败，返回代码 {process.returncode}")

                except Exception as e:
                    self.log(f"[错误] 烘焙 {bake_type} 时出错: {str(e)}")

            self.log("\n" + "="*60)
            self.log("烘焙过程已完成!")
            self.log("="*60)
            messagebox.showinfo("完成", "烘焙过程已完成!")

        except Exception as e:
            self.log(f"\n[错误] {str(e)}")
            messagebox.showerror("错误", str(e))

    def start_baking(self):
        """在单独的线程中启动烘焙"""
        thread = threading.Thread(target=self.run_baking, daemon=True)
        thread.start()

    def load_auto_config(self):
        """自动加载配置文件"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)

                # 加载sbsbaker路径
                if 'sbsbaker_path' in config:
                    self.sbsbaker_path.set(config['sbsbaker_path'])

                # 加载输出设置
                if 'output_name' in config:
                    self.output_name.set(config['output_name'])
                if 'resolution_width' in config:
                    self.resolution_width.set(config['resolution_width'])
                if 'resolution_height' in config:
                    self.resolution_height.set(config['resolution_height'])
                if 'output_format' in config:
                    self.output_format.set(config['output_format'])
                if 'normal_format' in config:
                    self.normal_format.set(config['normal_format'])

                # 加载其他选项
                if 'antialiasing' in config:
                    self.antialiasing.set(config['antialiasing'])
                if 'dilation_width' in config:
                    self.dilation_width.set(config['dilation_width'])
                if 'apply_diffusion' in config:
                    self.apply_diffusion.set(config['apply_diffusion'])
                if 'average_normals' in config:
                    self.average_normals.set(config['average_normals'])
                if 'ignore_backface' in config:
                    self.ignore_backface.set(config['ignore_backface'])
                if 'relative_to_bbox' in config:
                    self.relative_to_bbox.set(config['relative_to_bbox'])
                if 'max_frontal' in config:
                    self.max_frontal.set(config['max_frontal'])
                if 'max_rear' in config:
                    self.max_rear.set(config['max_rear'])
                if 'disable_gpu' in config:
                    self.disable_gpu.set(config['disable_gpu'])

                # 加载烘焙类型
                if 'bake_types' in config:
                    for k, v in config['bake_types'].items():
                        if k in self.bake_types:
                            self.bake_types[k].set(v)

                print(f"已加载配置: {self.config_file}")
            except Exception as e:
                print(f"加载配置失败: {str(e)}")

    def save_auto_config(self):
        """自动保存配置文件"""
        try:
            config = {
                'sbsbaker_path': self.sbsbaker_path.get(),
                'output_name': self.output_name.get(),
                'resolution_width': self.resolution_width.get(),
                'resolution_height': self.resolution_height.get(),
                'output_format': self.output_format.get(),
                'normal_format': self.normal_format.get(),
                'antialiasing': self.antialiasing.get(),
                'dilation_width': self.dilation_width.get(),
                'apply_diffusion': self.apply_diffusion.get(),
                'average_normals': self.average_normals.get(),
                'ignore_backface': self.ignore_backface.get(),
                'relative_to_bbox': self.relative_to_bbox.get(),
                'max_frontal': self.max_frontal.get(),
                'max_rear': self.max_rear.get(),
                'disable_gpu': self.disable_gpu.get(),
                'bake_types': {k: v.get() for k, v in self.bake_types.items()},
            }
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4, ensure_ascii=False)
        except Exception as e:
            print(f"保存配置失败: {str(e)}")

    def on_closing(self):
        """窗口关闭时保存配置"""
        self.save_auto_config()
        self.root.destroy()


def main():
    root = tk.Tk()
    app = AutoBakerGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
