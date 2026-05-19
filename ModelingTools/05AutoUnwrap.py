"""
Auto UV Unwrap Tool
自动UV展开工具，提供AutoUnwrap可视化界面
功能：
- 自动对OBJ模型进行UV展开
- 支持多种参数调整
- 支持批量UV展开处理
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import os
import subprocess
import shutil
import json
from datetime import datetime
import threading
from PIL import Image, ImageTk


class AutoUnwrapApp:
    """自动UV展开应用"""

    def __init__(self, root):
        self.root = root
        self.root.title("曲径 - UV展开")
        self.root.geometry("1200x867")  # 高度+67px适应header

        # 设置窗口图标
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Assets", "QujingIcon.png")
        if os.path.exists(icon_path):
            icon_image = Image.open(icon_path)
            icon_photo = ImageTk.PhotoImage(icon_image)
            self.root.iconphoto(True, icon_photo)
            self._icon_photo = icon_photo  # 保持引用防止垃圾回收

        # 配置
        self.config_file = "auto_unwrap_config.json"
        self.auto_unwrap_exe = ""  # AutoUnwrap可执行文件路径
        self.input_file = None
        self.output_file = None
        self.work_directory = None  # 工作目录

        # 加载配置
        self.load_config()

        # 创建界面
        self.setup_ui()

    def setup_ui(self):
        """创建用户界面"""
        # Header栏 - 67px高，白底，贯通左右
        header_frame = tk.Frame(self.root, height=67, bg='white')
        header_frame.pack(fill=tk.X, side=tk.TOP)
        header_frame.pack_propagate(False)

        # 左侧：职能文字标签
        func_label = tk.Label(header_frame, text="自动展UV",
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
        self.setup_config_section(left_panel)
        self.setup_file_section(left_panel)
        self.setup_unwrap_settings(left_panel)
        self.setup_action_section(left_panel)

        # ========== 右侧面板 ==========
        self.setup_log_section(right_panel)

    def setup_config_section(self, parent):
        """AutoUnwrap可执行文件配置区域"""
        config_frame = ttk.LabelFrame(parent, text="AutoUnwrap 可执行文件配置", padding=10)
        config_frame.pack(fill=tk.X, padx=5, pady=5)

        # 可执行文件路径
        ttk.Label(config_frame, text="可执行文件路径:").grid(row=0, column=0, sticky=tk.W, pady=5)

        self.exe_entry = ttk.Entry(config_frame, width=40)
        self.exe_entry.grid(row=0, column=1, sticky=tk.EW, padx=5)
        if self.auto_unwrap_exe:
            self.exe_entry.insert(0, self.auto_unwrap_exe)

        ttk.Button(config_frame, text="浏览", command=self.select_exe).grid(row=0, column=2, padx=5)
        ttk.Button(config_frame, text="保存", command=self.save_exe_path).grid(row=0, column=3, padx=5)

        # 状态标签
        initial_status = "状态: 已配置" if self.auto_unwrap_exe and os.path.exists(self.auto_unwrap_exe) else "状态: 未配置"
        initial_color = "green" if self.auto_unwrap_exe and os.path.exists(self.auto_unwrap_exe) else "red"
        self.config_status_label = ttk.Label(config_frame, text=initial_status, foreground=initial_color)
        self.config_status_label.grid(row=1, column=0, columnspan=4, sticky=tk.W, pady=5)

        config_frame.columnconfigure(1, weight=1)

    def setup_file_section(self, parent):
        """文件选择区域"""
        file_frame = ttk.LabelFrame(parent, text="输入/输出文件", padding=10)
        file_frame.pack(fill=tk.X, padx=5, pady=5)

        # 工作目录
        ttk.Label(file_frame, text="工作目录:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.workdir_entry = ttk.Entry(file_frame, width=35)
        self.workdir_entry.grid(row=0, column=1, sticky=tk.EW, padx=5)
        ttk.Button(file_frame, text="粘贴", command=self.paste_workdir).grid(row=0, column=2, padx=2)
        ttk.Button(file_frame, text="浏览", command=self.browse_workdir).grid(row=0, column=3, padx=2)

        # 输入文件
        ttk.Label(file_frame, text="输入OBJ:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.input_entry = ttk.Entry(file_frame, width=35)
        self.input_entry.grid(row=1, column=1, sticky=tk.EW, padx=5)
        ttk.Button(file_frame, text="浏览", command=self.select_input).grid(row=1, column=2, columnspan=2, padx=5)

        # 输出文件
        ttk.Label(file_frame, text="输出OBJ:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.output_entry = ttk.Entry(file_frame, width=35)
        self.output_entry.grid(row=2, column=1, sticky=tk.EW, padx=5)
        ttk.Button(file_frame, text="浏览", command=self.select_output).grid(row=2, column=2, columnspan=2, padx=5)

        # 文件信息显示
        self.file_info_label = ttk.Label(file_frame, text="未选择工作目录", foreground="gray")
        self.file_info_label.grid(row=3, column=0, columnspan=4, sticky=tk.W, pady=5)

        file_frame.columnconfigure(1, weight=1)

    def setup_unwrap_settings(self, parent):
        """UV展开参数设置区域"""
        settings_frame = ttk.LabelFrame(parent, text="UV展开参数设置", padding=10)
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

        # 纹理分辨率
        ttk.Label(scrollable_frame, text="纹理分辨率:").grid(row=row, column=0, sticky=tk.W, pady=3)
        self.resolution_var = tk.StringVar(value="1024")
        resolution_combo = ttk.Combobox(scrollable_frame, textvariable=self.resolution_var,
                                       values=["512", "1024", "2048", "4096"], width=15)
        resolution_combo.grid(row=row, column=1, sticky=tk.W, padx=5, pady=3)
        row += 1

        # 分离模式
        self.separate_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(scrollable_frame, text="分离模式 (按材质/光滑组分离)",
                       variable=self.separate_var).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=3)
        row += 1

        # 纵横比
        ttk.Label(scrollable_frame, text="纵横比:").grid(row=row, column=0, sticky=tk.W, pady=3)
        self.aspect_var = tk.StringVar(value="1.0")
        ttk.Entry(scrollable_frame, textvariable=self.aspect_var, width=15).grid(row=row, column=1, sticky=tk.W, padx=5, pady=3)
        row += 1

        # 使用法线
        self.normals_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(scrollable_frame, text="使用法线数据（更准确的展开）",
                       variable=self.normals_var).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=3)
        row += 1

        # UDIM数量
        ttk.Label(scrollable_frame, text="UDIM数量:").grid(row=row, column=0, sticky=tk.W, pady=3)
        self.udims_var = tk.StringVar(value="1")
        udims_combo = ttk.Combobox(scrollable_frame, textvariable=self.udims_var,
                                   values=["1", "2", "4", "8", "16"], width=15)
        udims_combo.grid(row=row, column=1, sticky=tk.W, padx=5, pady=3)
        row += 1

        # 允许重叠
        self.overlap_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(scrollable_frame, text="允许重叠 (减少接缝数量)",
                       variable=self.overlap_var).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=3)
        row += 1

        # 镜像处理
        self.mirror_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(scrollable_frame, text="镜像处理 (减少接缝数量)",
                       variable=self.mirror_var).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=3)
        row += 1

        # 世界空间缩放
        self.worldscale_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(scrollable_frame, text="使用UV世界空间缩放 (归一化到0-1范围)",
                       variable=self.worldscale_var).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=3)
        row += 1

        # 纹理密度
        ttk.Label(scrollable_frame, text="纹理密度 (像素/单位):").grid(row=row, column=0, sticky=tk.W, pady=3)
        self.density_var = tk.StringVar(value="1024")
        ttk.Entry(scrollable_frame, textvariable=self.density_var, width=15).grid(row=row, column=1, sticky=tk.W, padx=5, pady=3)
        row += 1

        # 高级处理选项分隔符
        ttk.Separator(scrollable_frame, orient='horizontal').grid(row=row, column=0, columnspan=2, sticky=tk.EW, pady=10)
        row += 1
        ttk.Label(scrollable_frame, text="高级处理选项:", font=("Arial", 9, "bold")).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=3)
        row += 1

        # Quad优化
        self.quad_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(scrollable_frame, text="四边形优化",
                       variable=self.quad_var).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=3)
        row += 1

        # 顶点焊接
        self.weld_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(scrollable_frame, text="自动焊接重合顶点",
                       variable=self.weld_var).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=3)
        row += 1

        # 松弛迭代次数
        ttk.Label(scrollable_frame, text="松弛迭代次数:").grid(row=row, column=0, sticky=tk.W, pady=3)
        self.relax_iterations_var = tk.StringVar(value="50")
        ttk.Entry(scrollable_frame, textvariable=self.relax_iterations_var, width=15).grid(row=row, column=1, sticky=tk.W, padx=5, pady=3)
        row += 1

        # 打包迭代次数
        ttk.Label(scrollable_frame, text="打包迭代次数:").grid(row=row, column=0, sticky=tk.W, pady=3)
        self.packing_iterations_var = tk.StringVar(value="4")
        ttk.Entry(scrollable_frame, textvariable=self.packing_iterations_var, width=15).grid(row=row, column=1, sticky=tk.W, padx=5, pady=3)
        row += 1

        # 光栅化分辨率
        ttk.Label(scrollable_frame, text="光栅化分辨率:").grid(row=row, column=0, sticky=tk.W, pady=3)
        self.rasterization_var = tk.StringVar(value="64")
        raster_combo = ttk.Combobox(scrollable_frame, textvariable=self.rasterization_var,
                                    values=["32", "64", "128", "256"], width=15)
        raster_combo.grid(row=row, column=1, sticky=tk.W, padx=5, pady=3)
        row += 1

        # 预设配置
        ttk.Separator(scrollable_frame, orient='horizontal').grid(row=row, column=0, columnspan=2, sticky=tk.EW, pady=10)
        row += 1
        ttk.Label(scrollable_frame, text="快速预设:", font=("Arial", 9, "bold")).grid(row=row, column=0, sticky=tk.W, pady=3)
        preset_frame = ttk.Frame(scrollable_frame)
        preset_frame.grid(row=row, column=1, sticky=tk.W, padx=5, pady=3)
        ttk.Button(preset_frame, text="游戏低模", command=lambda: self.apply_preset("game_low")).pack(side=tk.LEFT, padx=2)
        ttk.Button(preset_frame, text="通用", command=lambda: self.apply_preset("general")).pack(side=tk.LEFT, padx=2)
        ttk.Button(preset_frame, text="高质量", command=lambda: self.apply_preset("high")).pack(side=tk.LEFT, padx=2)
        row += 1
        preset_frame2 = ttk.Frame(scrollable_frame)
        preset_frame2.grid(row=row, column=1, sticky=tk.W, padx=5, pady=3)
        ttk.Button(preset_frame2, text="复杂模型", command=lambda: self.apply_preset("complex")).pack(side=tk.LEFT, padx=2)
        ttk.Button(preset_frame2, text="快速处理", command=lambda: self.apply_preset("fast")).pack(side=tk.LEFT, padx=2)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def setup_action_section(self, parent):
        """操作按钮区域"""
        action_frame = ttk.Frame(parent, padding=10)
        action_frame.pack(fill=tk.X, padx=5, pady=5)

        self.process_btn = ttk.Button(
            action_frame,
            text="开始UV展开",
            command=self.start_unwrap,
            state=tk.DISABLED
        )
        self.process_btn.pack(fill=tk.X, pady=5)

        self.batch_btn = ttk.Button(
            action_frame,
            text="批量处理文件夹",
            command=self.batch_unwrap,
            state=tk.DISABLED
        )
        self.batch_btn.pack(fill=tk.X, pady=5)

    def setup_log_section(self, parent):
        """日志输出区域"""
        log_frame = ttk.LabelFrame(parent, text="处理日志", padding=10)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.log_text = scrolledtext.ScrolledText(log_frame, wrap=tk.WORD, font=("Courier", 9))
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # 清空按钮
        ttk.Button(log_frame, text="清空日志", command=self.clear_log).pack(pady=5)

    # ========== 配置管理 ==========
    def load_config(self):
        """加载配置"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.auto_unwrap_exe = config.get("auto_unwrap_exe", "")
            except Exception as e:
                print(f"加载配置失败: {e}")

    def save_config(self):
        """保存配置"""
        try:
            config = {"auto_unwrap_exe": self.auto_unwrap_exe}
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存配置失败: {e}")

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
        """设置工作目录并自动查找OBJ文件"""
        self.work_directory = workdir
        self.workdir_entry.delete(0, tk.END)
        self.workdir_entry.insert(0, workdir)

        # 查找 03_LowPoly 文件夹
        lowpoly_folder = os.path.join(workdir, "03_LowPoly")

        if not os.path.exists(lowpoly_folder):
            self.file_info_label.config(
                text=f"✗ 未找到 03_LowPoly 文件夹",
                foreground="red"
            )
            self.log_message(f"警告: 在 {workdir} 中未找到 03_LowPoly 文件夹")
            return

        # 查找OBJ文件
        obj_files = [f for f in os.listdir(lowpoly_folder)
                     if f.lower().endswith('.obj')]

        if not obj_files:
            self.file_info_label.config(
                text=f"✗ 03_LowPoly 文件夹中未找到OBJ文件",
                foreground="orange"
            )
            self.log_message(f"警告: 03_LowPoly 文件夹中未找到OBJ文件")
            return

        # 如果有多个OBJ文件，让用户选择
        if len(obj_files) > 1:
            selected_obj = self.show_obj_selection_dialog(obj_files)
            if not selected_obj:
                self.file_info_label.config(
                    text=f"✗ 未选择OBJ文件",
                    foreground="orange"
                )
                return
            obj_file = selected_obj
        else:
            # 只有一个OBJ文件，直接使用
            obj_file = obj_files[0]

        # 设置输入文件
        obj_path = os.path.join(lowpoly_folder, obj_file)
        self.input_file = obj_path
        self.input_entry.delete(0, tk.END)
        self.input_entry.insert(0, obj_path)

        # 设置输出目录到 04_UV 文件夹
        output_folder = os.path.join(workdir, "04_UV")
        os.makedirs(output_folder, exist_ok=True)

        # 设置输出文件路径
        base_name = os.path.splitext(obj_file)[0]
        output_path = os.path.join(output_folder, f"{base_name}_unwrapped.obj")
        self.output_file = output_path
        self.output_entry.delete(0, tk.END)
        self.output_entry.insert(0, output_path)

        # 更新状态
        self.update_button_states()

        file_count_msg = f"找到 {len(obj_files)} 个OBJ文件" if len(obj_files) > 1 else "找到 1 个OBJ文件"
        self.file_info_label.config(
            text=f"✓ {file_count_msg}，已选择: {obj_file}",
            foreground="green"
        )
        self.log_message(f"已设置工作目录: {workdir}")
        self.log_message(f"输入文件: {obj_file}")
        self.log_message(f"输出目录: 04_UV")

        if len(obj_files) > 1:
            self.log_message(f"提示: 发现多个OBJ文件，已选择: {obj_file}")

    def show_obj_selection_dialog(self, obj_files):
        """显示OBJ文件选择对话框"""
        dialog = tk.Toplevel(self.root)
        dialog.title("选择OBJ文件")
        dialog.geometry("400x300")
        dialog.transient(self.root)
        dialog.grab_set()

        # 标题
        ttk.Label(dialog, text="发现多个OBJ文件，请选择一个:",
                 font=("Arial", 10, "bold")).pack(pady=10)

        # 列表框
        listbox_frame = ttk.Frame(dialog)
        listbox_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        scrollbar = ttk.Scrollbar(listbox_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        listbox = tk.Listbox(listbox_frame, yscrollcommand=scrollbar.set)
        listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=listbox.yview)

        for obj_file in obj_files:
            listbox.insert(tk.END, obj_file)

        # 默认选择第一个
        listbox.selection_set(0)

        selected_file = [None]

        def on_confirm():
            selection = listbox.curselection()
            if selection:
                selected_file[0] = listbox.get(selection[0])
            dialog.destroy()

        def on_cancel():
            dialog.destroy()

        # 按钮
        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(fill=tk.X, padx=10, pady=10)

        ttk.Button(btn_frame, text="确定", command=on_confirm).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="取消", command=on_cancel).pack(side=tk.LEFT, padx=5)

        # 双击也可以选择
        listbox.bind('<Double-Button-1>', lambda e: on_confirm())

        # 等待对话框关闭
        self.root.wait_window(dialog)

        return selected_file[0]

    # ========== 文件选择 ==========
    def select_exe(self):
        """选择AutoUnwrap可执行文件"""
        file_path = filedialog.askopenfilename(
            title="选择 AutoUnwrap 可执行文件",
            filetypes=[
                ("可执行文件", "*.exe"),
                ("所有文件", "*.*")
            ]
        )
        if file_path:
            self.exe_entry.delete(0, tk.END)
            self.exe_entry.insert(0, file_path)

    def save_exe_path(self):
        """保存可执行文件路径"""
        exe_path = self.exe_entry.get().strip()
        if not exe_path:
            messagebox.showwarning("警告", "请输入可执行文件路径")
            return

        if not os.path.exists(exe_path):
            messagebox.showerror("错误", "文件不存在")
            return

        self.auto_unwrap_exe = exe_path
        self.save_config()
        self.config_status_label.config(text="状态: 已配置", foreground="green")
        self.update_button_states()
        messagebox.showinfo("成功", "可执行文件路径已保存")
        self.log_message("AutoUnwrap 可执行文件配置成功")

    def select_input(self):
        """选择输入文件"""
        file_path = filedialog.askopenfilename(
            title="选择输入OBJ文件",
            filetypes=[
                ("OBJ文件", "*.obj"),
                ("所有文件", "*.*")
            ]
        )
        if file_path:
            self.input_file = file_path
            self.input_entry.delete(0, tk.END)
            self.input_entry.insert(0, file_path)

            # 自动设置输出路径
            base_name = os.path.splitext(file_path)[0]
            output_path = f"{base_name}_unwrapped.obj"
            self.output_file = output_path
            self.output_entry.delete(0, tk.END)
            self.output_entry.insert(0, output_path)

            self.update_button_states()
            self.log_message(f"已选择输入文件: {os.path.basename(file_path)}")

    def select_output(self):
        """选择输出文件"""
        file_path = filedialog.asksaveasfilename(
            title="保存输出OBJ文件",
            defaultextension=".obj",
            filetypes=[
                ("OBJ文件", "*.obj"),
                ("所有文件", "*.*")
            ]
        )
        if file_path:
            self.output_file = file_path
            self.output_entry.delete(0, tk.END)
            self.output_entry.insert(0, file_path)
            self.update_button_states()

    def update_button_states(self):
        """更新按钮状态"""
        exe_valid = self.auto_unwrap_exe and os.path.exists(self.auto_unwrap_exe)
        input_valid = self.input_file and os.path.exists(self.input_file)
        output_valid = self.output_file is not None

        if exe_valid and input_valid and output_valid:
            self.process_btn.config(state=tk.NORMAL)
        else:
            self.process_btn.config(state=tk.DISABLED)

        if exe_valid:
            self.batch_btn.config(state=tk.NORMAL)
        else:
            self.batch_btn.config(state=tk.DISABLED)

    # ========== 预设配置 ==========
    def apply_preset(self, preset_name):
        """应用预设配置"""
        if preset_name == "game_low":
            self.resolution_var.set("1024")
            self.separate_var.set(True)
            self.relax_iterations_var.set("30")
            self.packing_iterations_var.set("3")
            self.overlap_var.set(False)
            self.normals_var.set(False)
            self.log_message("已应用预设: 游戏低模")
        elif preset_name == "general":
            self.resolution_var.set("2048")
            self.separate_var.set(False)
            self.relax_iterations_var.set("50")
            self.packing_iterations_var.set("4")
            self.overlap_var.set(False)
            self.normals_var.set(False)
            self.log_message("已应用预设: 通用")
        elif preset_name == "high":
            self.resolution_var.set("4096")
            self.separate_var.set(False)
            self.relax_iterations_var.set("100")
            self.packing_iterations_var.set("8")
            self.overlap_var.set(False)
            self.normals_var.set(True)
            self.log_message("已应用预设: 高质量")
        elif preset_name == "complex":
            # 针对复杂模型的配置
            self.resolution_var.set("1024")
            self.separate_var.set(True)  # 启用分离模式
            self.relax_iterations_var.set("30")  # 减少迭代
            self.packing_iterations_var.set("2")  # 减少打包迭代
            self.overlap_var.set(True)  # 允许重叠以减少接缝
            self.normals_var.set(False)  # 不使用法线（更宽松）
            self.weld_var.set(True)
            self.rasterization_var.set("32")  # 降低光栅化分辨率
            self.log_message("已应用预设: 复杂模型（适合拓扑复杂的模型）")
        elif preset_name == "fast":
            # 快速处理配置
            self.resolution_var.set("512")
            self.separate_var.set(True)
            self.relax_iterations_var.set("10")  # 最少迭代
            self.packing_iterations_var.set("1")
            self.overlap_var.set(True)
            self.normals_var.set(False)
            self.rasterization_var.set("32")
            self.log_message("已应用预设: 快速处理（速度优先）")

    # ========== UV展开处理 ==========
    def build_command(self, input_path, output_path):
        """构建命令行参数"""
        cmd = [self.auto_unwrap_exe, input_path, output_path]

        # 添加所有参数
        cmd.extend(["-RESOLUTION", self.resolution_var.get()])
        cmd.extend(["-SEPARATE", "TRUE" if self.separate_var.get() else "FALSE"])
        cmd.extend(["-ASPECT", self.aspect_var.get()])
        cmd.extend(["-NORMALS", "TRUE" if self.normals_var.get() else "FALSE"])
        cmd.extend(["-UDIMS", self.udims_var.get()])
        cmd.extend(["-OVERLAP", "TRUE" if self.overlap_var.get() else "FALSE"])
        cmd.extend(["-MIRROR", "TRUE" if self.mirror_var.get() else "FALSE"])
        cmd.extend(["-WORLDSCALE", "TRUE" if self.worldscale_var.get() else "FALSE"])
        cmd.extend(["-DENSITY", self.density_var.get()])
        cmd.extend(["-QUAD", "TRUE" if self.quad_var.get() else "FALSE"])
        cmd.extend(["-WELD", "TRUE" if self.weld_var.get() else "FALSE"])
        cmd.extend(["-RELAX_ITERATIONS", self.relax_iterations_var.get()])
        cmd.extend(["-PACKING_ITERATIONS", self.packing_iterations_var.get()])
        cmd.extend(["-RASTERIZATION", self.rasterization_var.get()])

        return cmd

    def start_unwrap(self):
        """开始UV展开"""
        if not self.input_file or not os.path.exists(self.input_file):
            messagebox.showerror("错误", "输入文件不存在")
            return

        self.log_message("=" * 60)
        self.log_message(f"开始处理: {os.path.basename(self.input_file)}")
        self.process_btn.config(state=tk.DISABLED, text="处理中...")

        # 在新线程中执行
        threading.Thread(target=self._unwrap_thread, args=(self.input_file, self.output_file), daemon=True).start()

    def _analyze_unwrap_result(self, stdout):
        """分析UV展开结果，提取成功率信息"""
        if not stdout:
            return None

        import re
        # 查找 "in_polygons XXX compute_polygons XXX XX.XX%" 这样的行
        match = re.search(r'in_polygons\s+(\d+)\s+compute_polygons\s+(\d+)\s+([\d.]+)%', stdout)
        if match:
            in_poly = int(match.group(1))
            compute_poly = int(match.group(2))
            percentage = float(match.group(3))
            return f"展开成功率: {percentage:.2f}% ({in_poly}/{compute_poly} 多边形)"
        return None

    def _unwrap_thread(self, input_path, output_path):
        """UV展开工作线程"""
        try:
            cmd = self.build_command(input_path, output_path)

            self.log_message(f"执行命令: {' '.join(cmd)}")

            # 执行命令
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='utf-8',
                errors='replace'
            )

            # 获取输出
            stdout, stderr = process.communicate()

            if stdout:
                self.log_message("输出:")
                self.log_message(stdout)

            if stderr:
                self.log_message("错误/警告:")
                self.log_message(stderr)

            # 检查输出文件是否存在（某些情况下即使返回码非0，文件也可能已生成）
            if os.path.exists(output_path):
                # 分析日志中的成功率
                success_info = self._analyze_unwrap_result(stdout)

                if process.returncode == 0:
                    self.log_message(f"✓ 处理成功: {output_path}")
                    self.root.after(0, lambda: messagebox.showinfo("成功", f"UV展开完成！\n输出: {output_path}"))
                else:
                    # 返回码非0但文件已生成 - 部分成功
                    self.log_message(f"⚠ 部分成功 (返回码: {process.returncode})")
                    self.log_message(f"  输出文件已生成: {output_path}")
                    if success_info:
                        self.log_message(f"  {success_info}")
                    self.root.after(0, lambda si=success_info: messagebox.showwarning(
                        "部分成功",
                        f"UV展开部分完成，文件已生成但可能质量不佳。\n\n{si if si else ''}\n\n输出: {output_path}\n\n建议：\n1. 检查模型拓扑是否有问题\n2. 尝试调整参数（启用分离模式、减少迭代次数）\n3. 在3D软件中手动添加UV接缝"
                    ))
            else:
                if process.returncode == 0:
                    self.log_message("⚠ 警告: 命令执行成功但未生成输出文件")
                    self.root.after(0, lambda: messagebox.showwarning("警告", "处理完成但未生成输出文件"))
                else:
                    self.log_message(f"✗ 处理失败 (返回码: {process.returncode})")
                    self.log_message("  未生成输出文件")
                    self.root.after(0, lambda: messagebox.showerror("错误", "UV展开失败，未生成输出文件"))

        except Exception as e:
            self.log_message(f"✗ 错误: {str(e)}")
            self.root.after(0, lambda: messagebox.showerror("错误", f"处理失败:\n{str(e)}"))
        finally:
            self.root.after(0, lambda: self.process_btn.config(state=tk.NORMAL, text="开始UV展开"))

    def batch_unwrap(self):
        """批量处理文件夹"""
        folder = filedialog.askdirectory(title="选择包含OBJ文件的文件夹")
        if not folder:
            return

        # 查找所有OBJ文件
        obj_files = [f for f in os.listdir(folder) if f.lower().endswith('.obj')]

        if not obj_files:
            messagebox.showinfo("提示", "未找到OBJ文件")
            return

        # 创建输出文件夹
        output_folder = os.path.join(folder, "unwrapped")
        os.makedirs(output_folder, exist_ok=True)

        self.log_message("=" * 60)
        self.log_message(f"批量处理开始，共 {len(obj_files)} 个文件")
        self.log_message(f"输出文件夹: {output_folder}")

        self.batch_btn.config(state=tk.DISABLED, text="批量处理中...")

        # 在新线程中执行
        threading.Thread(
            target=self._batch_unwrap_thread,
            args=(folder, obj_files, output_folder),
            daemon=True
        ).start()

    def _batch_unwrap_thread(self, folder, obj_files, output_folder):
        """批量UV展开工作线程"""
        success_count = 0
        failed_count = 0

        for i, obj_file in enumerate(obj_files, 1):
            input_path = os.path.join(folder, obj_file)
            output_path = os.path.join(output_folder, obj_file)

            self.log_message(f"\n[{i}/{len(obj_files)}] 处理: {obj_file}")

            try:
                cmd = self.build_command(input_path, output_path)
                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding='utf-8',
                    errors='replace'
                )

                stdout, stderr = process.communicate()

                # 检查文件是否存在（比返回码更可靠）
                if os.path.exists(output_path):
                    if process.returncode == 0:
                        self.log_message(f"  ✓ 成功")
                        success_count += 1
                    else:
                        # 文件生成了但返回码非0 - 部分成功
                        success_info = self._analyze_unwrap_result(stdout)
                        self.log_message(f"  ⚠ 部分成功 ({success_info if success_info else '质量可能不佳'})")
                        success_count += 1  # 仍然计入成功，因为文件已生成
                else:
                    self.log_message(f"  ✗ 失败")
                    if stderr:
                        self.log_message(f"  错误: {stderr[:200]}")
                    failed_count += 1

            except Exception as e:
                self.log_message(f"  ✗ 错误: {str(e)}")
                failed_count += 1

        self.log_message("\n" + "=" * 60)
        self.log_message(f"批量处理完成！")
        self.log_message(f"成功: {success_count} / 失败: {failed_count} / 总计: {len(obj_files)}")
        self.log_message(f"输出位置: {output_folder}")

        self.root.after(0, lambda: self.batch_btn.config(state=tk.NORMAL, text="批量处理文件夹"))
        self.root.after(0, lambda: messagebox.showinfo(
            "完成",
            f"批量处理完成！\n\n成功: {success_count}\n失败: {failed_count}\n总计: {len(obj_files)}\n\n输出文件夹: {output_folder}"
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


def main():
    """主程序入口"""
    root = tk.Tk()
    app = AutoUnwrapApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
